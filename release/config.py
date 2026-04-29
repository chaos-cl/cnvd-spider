import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

HEADLESS = False

CNVD_BASE_URL = "https://www.cnvd.org.cn"
LOGIN_URL = f"{CNVD_BASE_URL}/user/login"
SHARE_DATA_URL = f"{CNVD_BASE_URL}/shareData/list"
SHARE_DATA_MAX = 600

CREDENTIALS = {
    "email": "YOUR_EMAIL",
    "password": "YOUR_PASSWORD",
}

DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")
RECORD_FILE = os.path.join(BASE_DIR, "download_record.json")
LOG_DIR = os.path.join(BASE_DIR, "logs")

DOWNLOAD_INTERVAL = (2, 8)
