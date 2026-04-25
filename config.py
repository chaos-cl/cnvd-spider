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
