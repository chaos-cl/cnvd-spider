import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

HEADLESS = False

CNVD_BASE_URL = "https://www.cnvd.org.cn"
LOGIN_URL = f"{CNVD_BASE_URL}/user/login"
SHARE_DATA_URL = f"{CNVD_BASE_URL}/shareData/list"
SHARE_DATA_MAX = 600

CREDENTIALS = {
    "email": "zoejoey@126.com",
    "password": "Letmein_821229",
}

LLM_CONFIG = {
    "base_url": "http://127.0.0.1:8000/v1",
    "api_key": "1234",
    "model": "Qwen3.6-35B-A3B-nvfp4",
    "timeout": 25,
}

CAPTCHA_PROMPT = (
    "识别这张验证码图片中的字符，只输出验证码内容，禁止输出任何其他文字、分析、推理或解释。\n"
    "规则：英文验证码只含字母不加空格；中文验证码不重复汉字；数学题只输出计算结果数字。"
)

DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
RECORD_FILE = os.path.join(BASE_DIR, "download_record.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")

DOWNLOAD_INTERVAL = (2, 8)
CAPTCHA_TIMEOUT = 30
