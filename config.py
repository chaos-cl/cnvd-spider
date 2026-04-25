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
    "请仔细识别这张验证码图片中的所有字符。\n"
    "验证码类型判断规则：\n"
    "- 如果是英文字母验证码：只包含字母(a-z, A-Z)，不包含任何数字或特殊字符，不要加空格\n"
    "- 如果是中文验证码：只包含汉字，每个字只出现一次，不要重复\n"
    "- 如果是数学四则运算题：只需输出计算结果的数字，不要输出算式（例如 3+5=8 只输出 8）\n"
    "\n"
    "输出规则：只输出识别结果，不要加任何解释、空格、标点或其他文字"
)

DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
RECORD_FILE = os.path.join(BASE_DIR, "download_record.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")

DOWNLOAD_INTERVAL = (2, 8)
CAPTCHA_TIMEOUT = 30
