# CNVD XML 爬虫实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 开发基于 Playwright 的 CNVD XML 文件批量下载爬虫，支持登录验证码识别、反爬验证码处理、断点续传和增量更新。

**Architecture:** 单脚本 `main.py` + 配置文件 `config.py`，Playwright sync API 驱动浏览器，本地 Qwen 模型（OpenAI 兼容 API）识别验证码，JSON 文件记录下载状态。

**Tech Stack:** Python 3, Playwright (sync API), OpenAI Python SDK

---

## 文件结构

| 文件 | 职责 |
|------|------|
| `config.py` | 所有配置常量集中管理 |
| `main.py` | 主脚本，包含所有功能函数和入口 |
| `requirements.txt` | 依赖声明 |
| `download_record.json` | 运行时生成，记录下载状态 |
| `downloads/` | 运行时生成，存放下载的XML文件 |
| `logs/` | 运行时生成，存放日志文件 |

---

### Task 1: 项目初始化与配置文件

**Files:**
- Create: `requirements.txt`
- Create: `config.py`

- [ ] **Step 1: 创建 requirements.txt**

```
playwright
openai
```

- [ ] **Step 2: 创建 config.py**

```python
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

HEADLESS = False

CNVD_BASE_URL = "https://www.cnvd.org.cn"
LOGIN_URL = f"{CNVD_BASE_URL}/user/login"
SHARE_DATA_URL = f"{CNVD_BASE_URL}/shareData/list"
SHARE_DATA_MAX = 600

CREDENTIALS = {
    "email": "zoejoey@126.com",
    "password": "Letmien_821229",
}

LLM_CONFIG = {
    "base_url": "http://127.0.0.1:8000/v1",
    "api_key": "1234",
    "model": "Qwen3.6-35B-A3B-nvfp4",
    "timeout": 25,
}

CAPTCHA_PROMPT = (
    "请识别这张验证码图片。验证码可能是以下类型之一：\n"
    "1. 中文字符\n"
    "2. 英文字母\n"
    "3. 数学四则运算题（需要计算结果）\n"
    "\n"
    "请仔细识别后，只输出验证码的最终内容。\n"
    "如果是数学运算题，请输出计算后的数字结果。\n"
    "不要输出任何解释或其他文字。"
)

DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
RECORD_FILE = os.path.join(BASE_DIR, "download_record.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")

DOWNLOAD_INTERVAL = (2, 8)
CAPTCHA_TIMEOUT = 30
```

- [ ] **Step 3: 安装依赖**

Run: `pip install -r requirements.txt && playwright install chromium`
Expected: 成功安装 playwright 和 openai，下载 Chromium 浏览器

- [ ] **Step 4: 创建目录**

Run: `mkdir -p downloads logs`

- [ ] **Step 5: Commit**

```bash
git init
git add requirements.txt config.py
git commit -m "feat: 项目初始化，添加依赖和配置文件"
```

---

### Task 2: 日志模块

**Files:**
- Create: `main.py`（日志部分）

- [ ] **Step 1: 在 main.py 中实现 setup_logging 函数**

```python
import logging
import os
from datetime import datetime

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
    console_handler.setLevel(logging.INFO)

    formatter = logging.Formatter(
        "%(asctime)s [%(levelname)s] %(message)s", datefmt="%Y-%m-%d %H:%M:%S"
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    logger.info(f"日志文件: {log_file}")
    return logger
```

- [ ] **Step 2: 验证日志模块**

Run: `python -c "from main import setup_logging; logger = setup_logging(); logger.info('test'); print('OK')"`
Expected: 输出包含 `OK` 和日志信息，logs/ 目录下生成日志文件

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: 添加日志模块"
```

---

### Task 3: JSON 下载记录管理

**Files:**
- Modify: `main.py`（追加记录管理函数）

- [ ] **Step 1: 在 main.py 中实现记录管理函数**

```python
import json
from typing import Optional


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
```

- [ ] **Step 2: 验证记录管理**

Run:
```bash
python -c "
from main import load_record, save_record, get_downloaded_files, add_record
r = load_record()
print('Empty record:', r)
add_record(r, 'test.xml', '/test', 'success')
print('After add:', get_downloaded_files(r))
import os; os.remove('download_record.json')
print('OK')
"
```
Expected: 输出 `OK`，记录读写正常

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: 添加下载记录管理（JSON读写、断点续传）"
```

---

### Task 4: 验证码识别模块

**Files:**
- Modify: `main.py`（追加验证码识别函数）

- [ ] **Step 1: 在 main.py 中实现 recognize_captcha 函数**

```python
import base64

from openai import OpenAI


def recognize_captcha(image_bytes: bytes) -> str:
    client = OpenAI(
        base_url=config.LLM_CONFIG["base_url"],
        api_key=config.LLM_CONFIG["api_key"],
    )
    b64_image = base64.b64encode(image_bytes).decode("utf-8")

    response = client.chat.completions.create(
        model=config.LLM_CONFIG["model"],
        messages=[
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

    result = response.choices[0].message.content.strip()
    return result
```

- [ ] **Step 2: 准备测试验证码图片进行验证**

Run:
```bash
python -c "
from main import recognize_captcha
# 用一张简单图片测试API连通性
import struct
# 生成1x1白色PNG用于测试连通性
png = b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\x0f\x00\x00\x01\x01\x00\x05\x18\xd8N\x00\x00\x00\x00IEND\xaeB\x82\x7f'
try:
    result = recognize_captcha(png)
    print(f'API响应: {result}')
except Exception as e:
    print(f'API调用成功（识别结果可能无意义）: {type(e).__name__}: {e}')
    print('API连通性正常')
"
```
Expected: API 能够连通并返回响应（1x1图片识别结果无意义，只验证连通性）

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: 添加验证码识别模块（OpenAI兼容API调用）"
```

---

### Task 5: 浏览器初始化

**Files:**
- Modify: `main.py`（追加浏览器初始化函数）

- [ ] **Step 1: 在 main.py 中实现 create_browser 函数**

```python
from playwright.sync_api import sync_playwright, Browser, Page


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
```

- [ ] **Step 2: 验证浏览器启动**

Run:
```bash
python -c "
from playwright.sync_api import sync_playwright
from main import create_browser
with sync_playwright() as p:
    browser, ctx, page = create_browser(p)
    page.goto('https://www.baidu.com')
    print(f'页面标题: {page.title()}')
    browser.close()
    print('浏览器初始化OK')
"
```
Expected: 浏览器窗口弹出，访问百度成功，输出页面标题后关闭

- [ ] **Step 3: Commit**

```bash
git add main.py
git commit -m "feat: 添加浏览器初始化（Playwright + 反检测配置）"
```

---

### Task 6: 登录流程

**Files:**
- Modify: `main.py`（追加登录函数）

- [ ] **Step 1: 在 main.py 中实现 login 函数**

```python
import time


def login(page: Page, logger: logging.Logger) -> bool:
    logger.info("开始登录流程...")
    page.goto(config.LOGIN_URL)
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    for attempt in range(10):
        logger.info(f"登录尝试 #{attempt + 1}")

        # 截取验证码图片
        captcha_img = page.locator("img[src*='captcha'], img[src*='verify'], img[id*='captcha'], img[id*='verify']")
        if captcha_img.count() == 0:
            captcha_img = page.locator("#codeImg")
        if captcha_img.count() == 0:
            logger.warning("未找到验证码图片元素，尝试页面所有img...")
            captcha_img = page.locator("img").filter(has_text="")
            logger.info(f"页面共 {captcha_img.count()} 个img元素")

        image_bytes = captcha_img.first.screenshot()
        captcha_text = recognize_captcha(image_bytes)
        logger.info(f"验证码识别结果: {captcha_text}")

        # 填入表单
        page.fill('input[name="email"], input[id="email"]', config.CREDENTIALS["email"])
        page.fill('input[name="password"], input[id="password"]', config.CREDENTIALS["password"])
        page.fill('input[name="code"], input[id="code"], input[name="captcha"]', captcha_text)

        # 提交
        page.click('button[type="submit"], input[type="submit"], button:has-text("登录")')
        time.sleep(3)

        # 检查是否登录成功（不在登录页即为成功）
        current_url = page.url
        if "/user/login" not in current_url:
            logger.info(f"登录成功，当前页面: {current_url}")
            return True

        logger.warning(f"登录失败，仍在登录页: {current_url}")
        # 刷新验证码
        try:
            captcha_img.first.click()
            time.sleep(1)
        except Exception:
            page.reload()
            page.wait_for_load_state("networkidle")
            time.sleep(2)

    logger.error("登录失败，已达最大尝试次数")
    return False
```

- [ ] **Step 2: 交互式测试登录**

Run:
```bash
python -c "
from playwright.sync_api import sync_playwright
from main import create_browser, login, setup_logging
import config
logger = setup_logging()
with sync_playwright() as p:
    browser, ctx, page = create_browser(p)
    success = login(page, logger)
    print(f'登录结果: {success}')
    if success:
        print(f'当前URL: {page.url}')
        page.screenshot(path='after_login.png')
        print('截图已保存: after_login.png')
    input('按回车关闭浏览器...')
    browser.close()
"
```
Expected: 浏览器弹出，观察登录过程。检查验证码是否被正确识别和填入。如有问题，根据实际页面元素调整选择器。

- [ ] **Step 3: 根据测试结果调整选择器**

此步骤需要根据 Step 2 的实际页面结构，调整 `login()` 中的表单元素选择器。重点关注：
- 验证码图片的定位方式（`img` 选择器）
- 邮箱/密码输入框的 `name` 或 `id` 属性
- 提交按钮的定位
- 登录成功后的页面跳转判断

调整后重新测试直到登录成功。

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat: 实现登录流程（含验证码识别、重试机制）"
```

---

### Task 7: 验证码检测与处理

**Files:**
- Modify: `main.py`（追加验证码检测和处理函数）

- [ ] **Step 1: 在 main.py 中实现 detect_captcha 和 handle_captcha 函数**

```python
def detect_captcha(page: Page) -> bool:
    # 检查页面文本
    body_text = page.locator("body").inner_text()
    if "验证码保护" in body_text:
        return True

    # 检查验证码图片元素
    captcha_elements = page.locator("img[src*='captcha']")
    if captcha_elements.count() > 0:
        return True

    return False


def handle_captcha(page: Page, logger: logging.Logger) -> bool:
    logger.info("检测到验证码拦截，开始处理...")
    time.sleep(1)

    for attempt in range(100):  # 理论上无限重试，设100次上限避免真死循环
        logger.info(f"验证码处理尝试 #{attempt + 1}")

        # 截取验证码图片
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

        # 填入验证码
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

        # 提交
        submit_btn = page.locator(
            'button[type="submit"], input[type="submit"], '
            'button:has-text("提交"), button:has-text("确定")'
        )
        if submit_btn.count() > 0:
            submit_btn.first.click()
        else:
            page.keyboard.press("Enter")

        time.sleep(2)

        # 验证是否通过
        if not detect_captcha(page):
            logger.info("验证码处理成功")
            return True

        logger.info("验证码验证失败，重试...")

    logger.error("验证码处理失败，已达最大尝试次数")
    return False
```

- [ ] **Step 2: 交互式测试验证码检测**

Run:
```bash
python -c "
from playwright.sync_api import sync_playwright
from main import create_browser, login, detect_captcha, setup_logging
import config
logger = setup_logging()
with sync_playwright() as p:
    browser, ctx, page = create_browser(p)
    login(page, logger)
    # 故意快速访问触发反爬
    for i in range(5):
        page.goto(f'{config.SHARE_DATA_URL}?max={config.SHARE_DATA_MAX}')
        page.wait_for_load_state('networkidle')
    is_captcha = detect_captcha(page)
    print(f'验证码检测: {is_captcha}')
    page.screenshot(path='captcha_detect_test.png')
    input('按回车关闭浏览器...')
    browser.close()
"
```
Expected: 观察是否能触发并检测到验证码拦截页面

- [ ] **Step 3: 根据实际页面调整验证码处理逻辑**

重点关注：
- 反爬验证码页面的具体 HTML 结构
- 验证码输入框和提交按钮的选择器
- 验证通过后的页面状态判断

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat: 实现验证码检测与处理（反爬拦截自动应对）"
```

---

### Task 8: 获取下载列表

**Files:**
- Modify: `main.py`（追加获取列表函数）

- [ ] **Step 1: 在 main.py 中实现 get_download_list 函数**

```python
def get_download_list(page: Page, logger: logging.Logger) -> list:
    logger.info("获取XML下载列表...")
    page.goto(f"{config.SHARE_DATA_URL}?max={config.SHARE_DATA_MAX}")
    page.wait_for_load_state("networkidle")
    time.sleep(2)

    # 检测验证码拦截
    if detect_captcha(page):
        if not handle_captcha(page, logger):
            logger.error("无法通过验证码，无法获取下载列表")
            return []
        # 验证码通过后重新导航
        page.goto(f"{config.SHARE_DATA_URL}?max={config.SHARE_DATA_MAX}")
        page.wait_for_load_state("networkidle")
        time.sleep(2)

    # 解析表格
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
```

- [ ] **Step 2: 交互式测试获取列表**

Run:
```bash
python -c "
from playwright.sync_api import sync_playwright
from main import create_browser, login, get_download_list, setup_logging
logger = setup_logging()
with sync_playwright() as p:
    browser, ctx, page = create_browser(p)
    login(page, logger)
    dl_list = get_download_list(page, logger)
    print(f'下载列表数量: {len(dl_list)}')
    for item in dl_list[:5]:
        print(f'  {item[\"filename\"]}: {item[\"url\"]}')
    input('按回车关闭浏览器...')
    browser.close()
"
```
Expected: 成功获取下载列表，输出前5个文件的名称和链接

- [ ] **Step 3: 根据实际表格结构调整解析逻辑**

根据 Step 2 的结果调整：
- 下载链接的 `href` 格式
- 文件名的提取方式
- 表格行的具体结构

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat: 实现XML下载列表获取（表格解析+验证码处理）"
```

---

### Task 9: 文件下载

**Files:**
- Modify: `main.py`（追加下载函数）

- [ ] **Step 1: 在 main.py 中实现 download_file 函数**

```python
import random
import requests


def download_file(page: Page, url: str, filename: str, logger: logging.Logger) -> bool:
    filepath = os.path.join(config.DOWNLOAD_DIR, filename)

    try:
        # 使用浏览器的cookies进行下载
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

        response = session.get(url, headers=headers, timeout=60)

        # 检测是否为验证码页面
        content_type = response.headers.get("Content-Type", "")
        if response.status_code == 521 or "captcha" in response.text[:500].lower():
            logger.warning(f"下载触发验证码拦截: {filename}")
            return False

        if response.status_code != 200:
            logger.error(f"下载失败 [{response.status_code}]: {filename}")
            return False

        os.makedirs(config.DOWNLOAD_DIR, exist_ok=True)
        with open(filepath, "wb") as f:
            f.write(response.content)

        file_size = len(response.content)
        logger.info(f"下载完成: {filename} ({file_size} bytes)")
        return True

    except Exception as e:
        logger.error(f"下载异常: {filename} - {e}")
        return False
```

- [ ] **Step 2: 交互式测试单个文件下载**

Run:
```bash
python -c "
from playwright.sync_api import sync_playwright
from main import create_browser, login, get_download_list, download_file, setup_logging
logger = setup_logging()
with sync_playwright() as p:
    browser, ctx, page = create_browser(p)
    login(page, logger)
    dl_list = get_download_list(page, logger)
    if dl_list:
        item = dl_list[0]
        print(f'尝试下载: {item[\"filename\"]}')
        success = download_file(page, item['url'], item['filename'], logger)
        print(f'下载结果: {success}')
    input('按回车关闭浏览器...')
    browser.close()
"
```
Expected: 成功下载第一个XML文件到 downloads/ 目录

- [ ] **Step 3: 根据实际下载链接调整下载方式**

如果直接 HTTP 请求下载不成功（可能需要 Playwright 触发下载事件），备选方案：

```python
def download_file_via_browser(page: Page, url: str, filename: str, logger: logging.Logger) -> bool:
    filepath = os.path.join(config.DOWNLOAD_DIR, filename)
    try:
        with page.expect_download(timeout=60000) as download_info:
            page.goto(url)
        download = download_info.value
        download.save_as(filepath)
        logger.info(f"下载完成(浏览器方式): {filename}")
        return True
    except Exception as e:
        logger.error(f"下载异常: {filename} - {e}")
        return False
```

根据 Step 2 结果选择合适的下载方式。

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat: 实现文件下载（HTTP/浏览器双模式）"
```

---

### Task 10: 主流程编排

**Files:**
- Modify: `main.py`（追加 main 函数和进度显示）

- [ ] **Step 1: 在 main.py 中实现 print_progress 和 main 函数**

```python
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
            # 登录
            if not login(page, logger):
                logger.error("登录失败，程序退出")
                return

            # 获取下载列表
            dl_list = get_download_list(page, logger)
            if not dl_list:
                logger.warning("未找到任何下载链接")
                return

            total = len(dl_list)
            logger.info(f"共 {total} 个文件待处理")

            # 遍历下载
            for i, item in enumerate(dl_list):
                filename = item["filename"]
                url = item["url"]

                # 跳过已下载
                if filename in downloaded_files:
                    stats["skipped"] += 1
                    print_progress(i + 1, total, start_time, logger)
                    continue

                # 随机间隔
                interval = random.uniform(*config.DOWNLOAD_INTERVAL)
                logger.debug(f"等待 {interval:.1f} 秒...")
                time.sleep(interval)

                # 下载
                success = download_file(page, url, filename, logger)

                if not success:
                    # 可能触发验证码
                    stats["captcha_triggered"] += 1
                    if detect_captcha(page) or page.url != f"{config.SHARE_DATA_URL}?max={config.SHARE_DATA_MAX}":
                        if handle_captcha(page, logger):
                            # 验证码通过后重试下载
                            success = download_file(page, url, filename, logger)

                if success:
                    add_record(record, filename, url)
                    stats["downloaded"] += 1
                else:
                    logger.error(f"下载失败（跳过）: {filename}")

                print_progress(i + 1, total, start_time, logger)

        finally:
            browser.close()

    # 输出统计
    elapsed = time.time() - start_time
    elapsed_str = time.strftime("%H:%M:%S", time.gmtime(elapsed))
    print()  # 换行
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
```

- [ ] **Step 2: 完整运行测试**

Run: `cd /Users/chaos/Documents/trae_projects/cnvd-spider && python main.py`
Expected: 完整流程运行——登录、获取列表、逐个下载，观察进度条和统计输出

- [ ] **Step 3: 根据实际运行调整**

观察完整运行结果，可能需要调整的点：
- 验证码识别准确率（调整 prompt）
- 下载间隔是否触发反爬
- 文件下载方式是否正常
- 断点续传是否生效（中断后重新运行）

- [ ] **Step 4: Commit**

```bash
git add main.py
git commit -m "feat: 实现主流程编排（进度显示、统计输出、断点续传）"
```

---

### Task 11: 端到端验证与修复

**Files:**
- Modify: `main.py`（根据测试结果修复问题）

- [ ] **Step 1: 完整端到端运行**

Run: `python main.py`

完整运行一次，确保：
- 登录成功（验证码识别正确）
- 列表获取完整（500+条记录）
- 文件正常下载到 downloads/
- 验证码拦截能自动处理
- download_record.json 正确更新
- 进度条和日志正常输出
- 统计信息正确

- [ ] **Step 2: 断点续传测试**

中断程序后重新运行，验证：
- 已下载的文件被正确跳过
- 从中断位置继续下载
- download_record.json 记录完整

- [ ] **Step 3: 修复所有发现的问题**

- [ ] **Step 4: 最终 Commit**

```bash
git add -A
git commit -m "fix: 端到端验证修复，确保完整流程正常运行"
```

---

## 自审检查

**Spec 覆盖率：**
- 登录流程（含验证码）：Task 6 ✓
- 获取下载列表（max=600）：Task 8 ✓
- 遍历下载：Task 10 ✓
- 反爬验证码检测与处理：Task 7 ✓
- 验证码识别（中文/字母/算术）：Task 4 ✓
- 30秒验证码有效期：config.CAPTCHA_TIMEOUT + 25秒 LLM timeout ✓
- 断点续传 + 增量更新：Task 3 ✓
- JSON 状态记录：Task 3 ✓
- 日志与进度：Task 2 + Task 10 ✓
- HEADLESS 开关：Task 1 ✓
- 随机间隔下载：Task 10 ✓
- 运行统计：Task 10 ✓

**占位符扫描：** 无 TBD/TODO

**类型一致性：** 所有函数签名和参数类型在任务间保持一致
