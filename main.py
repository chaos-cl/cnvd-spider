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


if __name__ == "__main__":
    logger = setup_logging()
    logger.info("测试日志模块")
