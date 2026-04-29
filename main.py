import base64
import json
import logging
import os
import random
import time
from datetime import datetime
from typing import Optional

from openai import OpenAI
from playwright.sync_api import sync_playwright, Browser, Page

import config


def setup_logging() -> logging.Logger:
    os.makedirs(config.LOG_DIR, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_file = os.path.join(config.LOG_DIR, f"cnvd_spider_{timestamp}.log")

    logger = logging.getLogger("cnvd_spider")
    logger.setLevel(logging.DEBUG)

    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.DEBUG)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info(f"日志文件: {log_file}")
    return logger


def load_record() -> dict:
    if os.path.exists(config.RECORD_FILE):
        with open(config.RECORD_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"last_update": None, "records": []}


def save_record(record: dict) -> None:
    record["last_update"] = datetime.now().isoformat(timespec="seconds")
    with open(config.RECORD_FILE, "w", encoding="utf-8") as f:
        json.dump(record, f, ensure_ascii=False, indent=2)


def get_downloaded_files(record: dict) -> set:
    return {r["filename"] for r in record["records"] if r["status"] == "success"}


def add_record(record: dict, filename: str, url: str, status: str = "success") -> None:
    record["records"].append({
        "filename": filename,
        "url": url,
        "download_time": datetime.now().isoformat(timespec="seconds"),
        "status": status,
    })
    save_record(record)


def preprocess_captcha(image_bytes: bytes) -> bytes:
    """验证码图片预处理：放大+灰度化"""
    from PIL import Image
    import io

    img = Image.open(io.BytesIO(image_bytes))

    width, height = img.size
    img = img.resize((width * 2, height * 2), Image.LANCZOS)
    img = img.convert("L")

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def recognize_captcha(image_bytes: bytes) -> str:
    t0 = time.time()
    processed = preprocess_captcha(image_bytes)

    client = OpenAI(
        base_url=config.LLM_CONFIG["base_url"],
        api_key=config.LLM_CONFIG["api_key"],
    )
    b64_image = base64.b64encode(processed).decode("utf-8")

    response = client.chat.completions.create(
        model=config.LLM_CONFIG["model"],
        messages=[
            {
                "role": "system",
                "content": "你是一个验证码识别工具。只输出验证码内容本身，绝对禁止输出分析、推理、解释或其他任何多余文字。",
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": config.CAPTCHA_PROMPT},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/png;base64,{b64_image}"},
                    },
                ],
            }
        ],
        timeout=config.LLM_CONFIG["timeout"],
    )

    msg = response.choices[0].message
    result = ""
    if msg.content:
        result = msg.content
    # 兼容思考模式：content为空时从reasoning_content提取
    elif hasattr(msg, "reasoning_content") and msg.reasoning_content:
        import re
        # 从推理内容中提取最后一行的短文本
        lines = msg.reasoning_content.strip().split("\n")
        for line in reversed(lines):
            line = line.strip().strip("*").strip()
            if line and len(line) <= 10:
                result = line
                break

    result = result.replace(" ", "")

    # 后处理：如果模型输出了多行或包含推理内容，只取第一行
    lines = [l.strip() for l in result.split("\n") if l.strip() and not l.strip().startswith("*")]
    if lines:
        result = lines[0]

    # 如果结果包含中文标点或解释性关键词，尝试提取纯验证码
    import re
    # 去掉常见推理前缀
    result = re.sub(r'^(验证码|识别结果|结果|答案是?|答案)[是为：:\s]*', '', result)
    result = result.strip('。.，,：:！!')

    logger = logging.getLogger("cnvd_spider")
    logger.debug(f"LLM识别耗时: {time.time()-t0:.1f}s 原始输出: [{response.choices[0].message.content}] 处理后: [{result}]")
    return result


def create_browser(playwright: sync_playwright) -> tuple:
    browser = playwright.chromium.launch(
        headless=config.HEADLESS,
        args=["--disable-blink-features=AutomationControlled"],
    )
    context = browser.new_context(
        viewport={"width": 1920, "height": 1080},
        user_agent=(
            "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/120.0.0.0 Safari/537.36"
        ),
    )
    page = context.new_page()
    return browser, context, page


def handle_captcha_protection(page: Page, logger: logging.Logger) -> bool:
    """处理访问网站时触发的验证码保护页面。提交后直接导航到列表页，不等待跳转。"""
    try:
        title = page.title()
    except Exception:
        page.wait_for_load_state("networkidle")
        time.sleep(2)
        title = page.title()

    if "验证码保护" not in title:
        return True

    logger.info("遇到验证码保护页面，开始处理...")
    for attempt in range(100):
        logger.info(f"保护验证码尝试 #{attempt + 1}")

        logger.debug("定位验证码图片...")
        captcha_img = page.locator("img[alt='验证码']")
        if captcha_img.count() == 0:
            captcha_img = page.locator("img[src*='captcha']")
        if captcha_img.count() == 0:
            logger.debug("未找到验证码图片，刷新页面...")
            page.reload()
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            continue

        logger.debug("截取验证码图片...")
        image_bytes = captcha_img.first.screenshot()
        logger.debug(f"验证码图片大小: {len(image_bytes)} bytes，开始识别...")
        captcha_text = recognize_captcha(image_bytes)
        logger.info(f"保护验证码识别: {captcha_text}")

        # 逐字输入触发JS事件
        logger.debug("输入验证码...")
        input_box = page.locator("input[type='text']")
        input_box.click()
        input_box.fill("")
        for ch in captcha_text:
            page.keyboard.type(ch, delay=100)
            time.sleep(0.1)

        time.sleep(1)

        # 点击提交
        logger.debug("点击提交按钮...")
        submit = page.locator("button:has-text('提交')")
        try:
            if not submit.is_disabled():
                submit.click()
            else:
                page.evaluate("document.querySelector('button[type=submit]').disabled = false")
                time.sleep(0.3)
                submit.click()
        except Exception:
            page.evaluate("document.querySelector('button[type=submit]').disabled = false")
            page.evaluate("document.querySelector('button[type=submit]').click()")

        logger.debug("等待验证码提交结果...")

        # 等待页面可能发生的跳转
        time.sleep(1)
        try:
            page.wait_for_load_state("networkidle", timeout=5000)
        except Exception:
            pass

        # 检查是否已离开验证码保护页面
        try:
            current_title = page.title()
            current_url = page.url
        except Exception:
            page.wait_for_load_state("networkidle")
            time.sleep(1)
            current_title = page.title()
            current_url = page.url

        logger.debug(f"提交后状态 - URL: {current_url}, 标题: {current_title}")

        if "验证码保护" not in current_title:
            logger.info(f"验证码通过（页面已跳转到: {current_url}）")
            return True

        # 仍在验证码页面，检查按钮是否disabled
        try:
            submit = page.locator("button:has-text('提交')")
            if submit.count() > 0 and submit.is_disabled():
                logger.info("验证码通过（按钮已disabled）")
                return True
        except Exception:
            pass

        # 仍在验证码页面，检查是否显示错误信息
        time.sleep(1)
        error_msg = page.locator("xpath=/html/body/div[1]/div/div")
        if error_msg.count() > 0:
            error_text = error_msg.first.inner_text().strip()
            if "错误" in error_text or "不正确" in error_text or "过期" in error_text:
                logger.info(f"验证码错误: {error_text}，刷新重试...")
                refresh = page.locator("xpath=/html/body/div[1]/div/span/a")
                if refresh.count() > 0:
                    refresh.click()
                else:
                    page.reload()
                    page.wait_for_load_state("networkidle")
                time.sleep(1)
                continue

    logger.error("保护验证码处理失败")
    return False


def login(page: Page, logger: logging.Logger) -> bool:
    logger.info("开始登录流程...")
    page.goto(config.LOGIN_URL)
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    # 先处理验证码保护页面
    if not handle_captcha_protection(page, logger):
        return False

    # 确保在登录页
    if "/user/login" not in page.url:
        page.goto(config.LOGIN_URL)
        page.wait_for_load_state("networkidle")
        time.sleep(2)

    logger.info("进入登录页，开始填写表单...")
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    for attempt in range(10):
        logger.info(f"登录尝试 #{attempt + 1}")

        # 检查是否又触发了保护验证码
        try:
            current_title = page.title()
        except Exception:
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            current_title = page.title()
        if "验证码保护" in current_title:
            logger.info("登录页触发保护验证码，重新处理...")
            if not handle_captcha_protection(page, logger):
                return False
            page.goto(config.LOGIN_URL)
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            continue

        # 填入邮箱
        logger.debug("填写邮箱...")
        page.fill("input#email", config.CREDENTIALS["email"])

        # 先识别验证码并填入（避免后续操作导致密码清空）
        logger.debug("截取登录验证码...")
        captcha_img = page.locator("img#codeSpan")
        if captcha_img.count() == 0:
            captcha_img = page.locator("img[src*='myCode']")
        logger.debug(f"找到验证码图片: {captcha_img.count()} 个")
        image_bytes = captcha_img.first.screenshot()
        logger.debug(f"验证码图片大小: {len(image_bytes)} bytes，开始识别...")
        captcha_text = recognize_captcha(image_bytes)
        logger.info(f"登录验证码识别: {captcha_text}")

        page.fill("input#myCode", captcha_text)

        # 最后填密码，填完立即提交
        page.fill("input#password", config.CREDENTIALS["password"])

        # 点击提交按钮 subForm()
        login_btn = page.locator("a[onclick*='subForm']")
        if login_btn.count() > 0:
            login_btn.first.click()
        else:
            page.locator("form").evaluate("el => el.submit()")

        time.sleep(5)

        try:
            current_url = page.url
        except Exception:
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            current_url = page.url

        # 等待跳转完成：/doLogin/loginForm 是表单处理中间页，需等最终跳转
        if "/doLogin" in current_url:
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            current_url = page.url

        # 检查页面错误消息判断登录是否真正成功
        try:
            body_text = page.locator("body").inner_text()
        except Exception:
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            body_text = page.locator("body").inner_text()

        if "验证码不正确" in body_text:
            logger.warning("登录验证码不正确，重试...")
            captcha_img = page.locator("img#codeSpan")
            if captcha_img.count() > 0:
                captcha_img.click()
                time.sleep(1)
            continue

        if "密码错误" in body_text or "用户不存在" in body_text:
            logger.error("账号或密码错误")
            return False

        if "登录" not in body_text[:50] and "/user/login" not in current_url:
            logger.info(f"登录成功，当前页面: {current_url}")
            return True

        # 检查是否又触发了保护验证码
        try:
            title = page.title()
        except Exception:
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            title = page.title()

        if "验证码保护" in title:
            if not handle_captcha_protection(page, logger):
                return False
            page.goto(config.LOGIN_URL)
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            continue

        logger.warning(f"登录失败，仍在登录页")
        # 刷新登录验证码
        captcha_img = page.locator("img#codeSpan")
        if captcha_img.count() > 0:
            captcha_img.click()
            time.sleep(1)

    logger.error("登录失败，已达最大尝试次数")
    return False


def detect_captcha(page: Page) -> bool:
    body_text = page.locator("body").inner_text()
    if "验证码保护" in body_text:
        return True
    captcha_elements = page.locator("img[src*='captcha']")
    if captcha_elements.count() > 0:
        return True
    return False


def handle_captcha(page: Page, logger: logging.Logger) -> bool:
    logger.info("检测到验证码拦截，开始处理...")
    time.sleep(1)

    for attempt in range(100):
        logger.info(f"验证码处理尝试 #{attempt + 1}")

        captcha_img = page.locator("img[src*='captcha']")
        if captcha_img.count() == 0:
            captcha_img = page.locator("img[src*='verify']")
        if captcha_img.count() == 0:
            logger.warning("未找到验证码图片，尝试刷新页面...")
            page.reload()
            page.wait_for_load_state("networkidle")
            time.sleep(2)
            continue

        image_bytes = captcha_img.first.screenshot()
        captcha_text = recognize_captcha(image_bytes)
        logger.info(f"验证码识别结果: {captcha_text}")

        captcha_input = page.locator(
            'input[name="captcha"], input[name="code"], '
            'input[id="captcha"], input[id="code"], '
            'input[type="text"]'
        )
        if captcha_input.count() > 0:
            captcha_input.first.fill(captcha_text)
        else:
            logger.warning("未找到验证码输入框")
            page.screenshot(path="captcha_page_debug.png")
            continue

        submit_btn = page.locator(
            'button[type="submit"], input[type="submit"], '
            'button:has-text("提交"), button:has-text("确定")'
        )
        if submit_btn.count() > 0:
            submit_btn.first.click()
        else:
            page.keyboard.press("Enter")

        time.sleep(2)

        if not detect_captcha(page):
            logger.info("验证码处理成功")
            return True

        logger.info("验证码验证失败，点击刷新验证码...")
        try:
            refresh_link = page.locator("xpath=/html/body/div[1]/div/span/a")
            if refresh_link.count() > 0:
                refresh_link.click()
            else:
                page.reload()
                page.wait_for_load_state("networkidle")
            time.sleep(1)
        except Exception:
            page.reload()
            page.wait_for_load_state("networkidle")
            time.sleep(2)

    logger.error("验证码处理失败，已达最大尝试次数")
    return False


def get_download_list(page: Page, logger: logging.Logger) -> list:
    logger.info("获取XML下载列表...")
    page.goto(f"{config.SHARE_DATA_URL}?max={config.SHARE_DATA_MAX}")
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    if detect_captcha(page):
        if not handle_captcha(page, logger):
            logger.error("无法通过验证码，无法获取下载列表")
            return []
        page.goto(f"{config.SHARE_DATA_URL}?max={config.SHARE_DATA_MAX}")
        page.wait_for_load_state("networkidle")
        time.sleep(2)

    table_xpath = "/html/body/div[4]/div[1]/div/div[2]/table/tbody"
    table = page.locator(f"xpath={table_xpath}")
    rows = table.locator("tr")
    row_count = rows.count()
    logger.info(f"表格共 {row_count} 行")

    download_list = []
    for i in range(row_count):
        row = rows.nth(i)
        links = row.locator("a")
        for j in range(links.count()):
            link = links.nth(j)
            href = link.get_attribute("href")
            text = link.inner_text().strip()
            if href and ("download" in href or ".xml" in href or "XML" in text.upper()):
                filename = text if text.endswith(".xml") else f"{text}.xml"
                download_list.append({
                    "url": href if href.startswith("http") else f"{config.CNVD_BASE_URL}{href}",
                    "filename": filename.replace("/", "_").replace("\\", "_"),
                })

    logger.info(f"共找到 {len(download_list)} 个下载链接")
    return download_list


class CaptchaTriggered(Exception):
    """下载触发验证码拦截"""
    pass


def download_file(page: Page, url: str, filename: str, logger: logging.Logger) -> bool:
    filepath = os.path.join(config.DOWNLOAD_DIR, filename)
    os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)

    # HTTP请求下载（优先，更快）
    try:
        import requests
        cookies = page.context.cookies()
        session = requests.Session()
        for cookie in cookies:
            session.cookies.set(cookie["name"], cookie["value"], domain=cookie.get("domain", ""))

        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            "Referer": page.url,
        }

        response = session.get(url, headers=headers, timeout=60, allow_redirects=False)

        # 检测521验证码拦截
        if response.status_code == 521:
            logger.warning(f"下载触发521验证码拦截: {filename}")
            raise CaptchaTriggered(f"HTTP 521: {filename}")

        # 检测响应内容中的验证码特征
        content_type = response.headers.get("Content-Type", "")
        if "text/html" in content_type and ("验证码保护" in response.text[:1000] or "captcha" in response.text[:500].lower()):
            logger.warning(f"下载响应包含验证码页面: {filename}")
            raise CaptchaTriggered(f"验证码页面: {filename}")

        if response.status_code != 200:
            logger.error(f"下载失败 [{response.status_code}]: {filename}")
            return False

        with open(filepath, "wb") as f:
            f.write(response.content)

        file_size = len(response.content)
        logger.info(f"下载完成: {filename} ({file_size} bytes)")
        return True
    except CaptchaTriggered:
        raise
    except Exception as e:
        logger.error(f"HTTP下载异常: {filename} - {e}")
        return False


def print_progress(current: int, total: int, start_time: float, logger: logging.Logger) -> None:
    elapsed = time.time() - start_time
    speed = current / elapsed if elapsed > 0 else 0
    remaining = (total - current) / speed if speed > 0 else 0
    remaining_str = time.strftime("%H:%M:%S", time.gmtime(remaining))

    filled = int(40 * current / total)
    bar = "█" * filled + "░" * (40 - filled)
    pct = current / total * 100

    msg = f"\r进度: [{bar}] {pct:.1f}% ({current}/{total}) | 速度: {speed:.2f}file/s | 剩余: {remaining_str}"
    print(msg, end="", flush=True)
    if current % 10 == 0 or current == total:
        logger.info(f"下载进度: {current}/{total} [{pct:.1f}%]")


def main():
    start_time = time.time()
    logger = setup_logging()
    logger.info("=" * 50)
    logger.info("CNVD XML 爬虫启动")
    logger.info(f"无头模式: {config.HEADLESS}")

    os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)

    record = load_record()
    downloaded_files = get_downloaded_files(record)
    logger.info(f"已有下载记录: {len(downloaded_files)} 个文件")

    stats = {"downloaded": 0, "skipped": 0, "captcha_triggered": 0}

    with sync_playwright() as p:
        browser, context, page = create_browser(p)
        try:
            if not login(page, logger):
                logger.error("登录失败，程序退出")
                return

            dl_list = get_download_list(page, logger)
            if not dl_list:
                logger.warning("未找到任何下载链接")
                return

            total = len(dl_list)
            logger.info(f"共 {total} 个文件待处理")

            i = 0
            while i < len(dl_list):
                item = dl_list[i]
                filename = item["filename"]
                url = item["url"]

                if filename in downloaded_files:
                    stats["skipped"] += 1
                    print_progress(i + 1, total, start_time, logger)
                    i += 1
                    continue

                interval = random.uniform(*config.DOWNLOAD_INTERVAL)
                logger.debug(f"等待 {interval:.1f} 秒...")
                time.sleep(interval)

                try:
                    success = download_file(page, url, filename, logger)

                    if success:
                        add_record(record, filename, url)
                        stats["downloaded"] += 1
                        downloaded_files.add(filename)
                    else:
                        logger.error(f"下载失败（跳过）: {filename}")
                        add_record(record, filename, url, status="failed")

                    print_progress(i + 1, total, start_time, logger)
                    i += 1

                except CaptchaTriggered as e:
                    stats["captcha_triggered"] += 1
                    logger.warning(f"下载触发验证码拦截: {e}，开始处理...")

                    # 用浏览器访问触发保护页
                    try:
                        page.goto(url, timeout=60000)
                        page.wait_for_load_state("networkidle", timeout=60000)
                    except Exception:
                        logger.warning("导航到下载URL超时，尝试继续...")
                        page.wait_for_load_state("networkidle", timeout=10000)
                    time.sleep(2)

                    # 处理验证码保护
                    if not handle_captcha_protection(page, logger):
                        logger.error("验证码处理失败，程序退出")
                        break

                    # 重新获取下载列表
                    logger.info("验证码已通过，重新获取下载列表...")
                    dl_list = get_download_list(page, logger)
                    if not dl_list:
                        logger.warning("重新获取列表失败")
                        break
                    total = len(dl_list)
                    logger.info(f"重新获取列表成功，共 {total} 个文件，从第 {i+1} 个继续")

                    # 不递增i，重试当前文件
                    continue

                except Exception as e:
                    logger.error(f"下载异常: {filename} - {e}")
                    add_record(record, filename, url, status="failed")
                    i += 1

        except Exception as e:
            logger.error(f"程序异常: {e}")
        finally:
            try:
                browser.close()
            except Exception:
                pass

    elapsed = time.time() - start_time
    elapsed_str = time.strftime("%H:%M:%S", time.gmtime(elapsed))
    print()
    summary = (
        f"\n本次运行统计:\n"
        f"  新下载: {stats['downloaded']} 个文件\n"
        f"  跳过(已存在): {stats['skipped']} 个文件\n"
        f"  总耗时: {elapsed_str}\n"
        f"  验证码触发: {stats['captcha_triggered']} 次"
    )
    print(summary)
    logger.info(summary)


if __name__ == "__main__":
    main()
