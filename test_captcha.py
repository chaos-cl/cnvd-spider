"""验证码识别测试脚本 - 使用LM Studio本地模型"""
import base64
import os
import time
from pathlib import Path
from openai import OpenAI

LMSTUDIO_BASE_URL = "http://localhost:1234/v1"
LMSTUDIO_API_KEY = "lm-studio"
LMSTUDIO_MODEL = "qwen3-vl-8b-instruct-mlx"
TEST_ROUNDS = 5

PROTECTION_PROMPT = (
    "这是一个验证码图片。请识别其中的内容。\n"
    "如果是算术题，只输出计算结果的数字，不要输出算式。\n"
    "如果是英文字母，只输出字母，严格区分大小写。\n"
    "如果是汉字，只输出汉字。\n"
    "不要输出任何解释、算式、等号或其他文字。"
)

LOGIN_PROMPT = (
    "这是一个验证码图片。请识别其中的英文字母或数字。\n"
    "严格区分大小写，仔细辨认每个字符，不要遗漏或增加。\n"
    "只输出验证码内容，不要输出任何其他文字。"
)


def get_model_name(client: OpenAI) -> str:
    try:
        models = client.models.list()
        for m in models.data:
            print(f"  可用模型: {m.id}")
            if LMSTUDIO_MODEL in m.id.lower():
                return m.id
        return models.data[0].id
    except Exception:
        return LMSTUDIO_MODEL


def preprocess_image(image_bytes: bytes) -> tuple:
    """不预处理，返回原始bytes"""
    return image_bytes, None


def postprocess_result(raw: str) -> str:
    """后处理：如果输出包含算式，提取结果"""
    import re
    text = raw.strip()
    # 如果包含 "数字=数字" 形式，取等号后的数字
    m = re.search(r'=\s*(-?\d+)\s*$', text)
    if m:
        return m.group(1)
    # 如果包含 "数字 op 数字" 形式的算式，尝试计算
    m = re.match(r'^[\d+\-*/×÷Xx\s]+\d\s*[=？?]?$', text)
    if m:
        try:
            expr = text.replace('X', '*').replace('x', '*').replace('×', '*').replace('÷', '/').replace('=', '').replace('？', '').replace('?', '').strip()
            result = eval(expr)
            return str(int(result))
        except Exception:
            pass
    return text


def recognize(client: OpenAI, model: str, image_path: str, prompt: str) -> tuple:
    with open(image_path, "rb") as f:
        image_bytes = f.read()

    processed_bytes, mime = preprocess_image(image_bytes)

    if mime is None:
        ext = Path(image_path).suffix.lstrip(".")
        mime = f"image/{ext}" if ext != "jpg" else "image/jpeg"

    b64 = base64.b64encode(processed_bytes).decode("utf-8")

    t0 = time.time()
    response = client.chat.completions.create(
        model=model,
        messages=[
            {
                "role": "system",
                "content": "你是一个验证码识别工具。只输出验证码内容本身，绝对禁止输出分析、推理、解释或其他任何多余文字。",
            },
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:{mime};base64,{b64}"},
                    },
                ],
            },
        ],
        temperature=0.1,
        max_tokens=50,
    )
    elapsed = time.time() - t0
    raw = response.choices[0].message.content or ""
    result = raw.strip().replace(" ", "").split("\n")[0]
    result = postprocess_result(result)
    return result, raw.strip(), elapsed


def test_directory(client: OpenAI, model: str, dir_path: str, prompt: str, label: str):
    print(f"\n{'='*60}")
    print(f"测试目录: {label} ({dir_path})")
    print(f"提示词: {prompt[:60]}...")
    print(f"{'='*60}")

    files = sorted(Path(dir_path).iterdir())
    total = 0
    correct = 0

    for f in files:
        if not f.is_file() or f.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue

        expected = f.stem
        results = []
        times = []

        for i in range(TEST_ROUNDS):
            result, raw, elapsed = recognize(client, model, str(f), prompt)
            results.append(result)
            times.append(elapsed)

        matches = sum(1 for r in results if r.lower() == expected.lower())
        total += 1
        correct += 1 if matches > 0 else 0

        print(f"\n  [{expected}] (文件: {f.name})")
        for i, (r, t) in enumerate(zip(results, times)):
            mark = "OK" if r.lower() == expected.lower() else "FAIL"
            print(f"    #{i+1} [{mark}] {r}  ({t:.1f}s)")
        print(f"    命中率: {matches}/{TEST_ROUNDS}  平均耗时: {sum(times)/len(times):.1f}s")

    print(f"\n--- {label} 汇总: 至少1次正确 {correct}/{total} ---")


def main():
    client = OpenAI(base_url=LMSTUDIO_BASE_URL, api_key=LMSTUDIO_API_KEY)
    model = get_model_name(client)
    print(f"模型: {model}")

    base_dir = os.path.dirname(os.path.abspath(__file__))
    test_cap_dir = os.path.join(base_dir, "test_cap")
    test_login_dir = os.path.join(base_dir, "test_login")

    if os.path.isdir(test_cap_dir):
        test_directory(client, model, test_cap_dir, PROTECTION_PROMPT, "保护验证码")
    if os.path.isdir(test_login_dir):
        test_directory(client, model, test_login_dir, LOGIN_PROMPT, "登录验证码")


if __name__ == "__main__":
    main()
