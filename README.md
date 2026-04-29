# CNVD Spider

CNVD（国家信息安全漏洞共享平台）漏洞信息爬虫，基于 Playwright 浏览器自动化 + LLM 验证码识别，自动下载漏洞详情附件。

## 功能特性

- **自动登录** — Playwright 模拟浏览器登录 CNVD 平台
- **智能验证码识别** — 调用 LLM（通过 OpenAI 兼容 API）识别图形验证码，自动重试
- **附件批量下载** — 遍历漏洞列表，自动下载详情附件
- **断点续传** — 下载记录持久化，跳过已下载文件
- **日志记录** — 完整的运行日志，含验证码截图、识别耗时等调试信息

## 技术栈

- Python 3.12+
- [Playwright](https://playwright.dev/python/) — 浏览器自动化
- [OpenAI Python SDK](https://github.com/openai/openai-python) — LLM API 调用（验证码识别）
- Pillow — 验证码图片预处理（放大 + 灰度化）

## 快速开始

### 安装依赖

```bash
# 使用 uv（推荐）
uv sync

# 或使用 pip
pip install playwright openai pillow
playwright install chromium
```

### 配置

编辑 `config.py`，填写以下信息：

```python
CNVD_USERNAME = "your_username"
CNVD_PASSWORD = "your_password"

# LLM API（用于验证码识别，兼容 OpenAI 接口）
LLM_BASE_URL = "https://your-llm-api/v1"
LLM_API_KEY = "your-api-key"
LLM_MODEL = "your-model-name"
```

### 运行

```bash
python main.py
```

## 项目结构

```
cnvd-spider/
├── main.py           # 主程序：登录、验证码处理、下载逻辑
├── config.py         # 配置文件（账号、API、路径等）
├── logs/             # 运行日志
├── downloads/        # 下载的附件
├── downloads_done/   # 已完成的下载
└── download_record.json  # 下载记录（断点续传）
```

## 验证码处理流程

1. 检测页面是否出现验证码拦截
2. 截取验证码图片，预处理（2x 放大 + 灰度化）
3. 发送至 LLM 进行识别
4. 自动填写并提交验证码
5. 验证失败则刷新验证码重试，最多 100 次

## 注意事项

- 请合理控制请求频率，避免对 CNVD 平台造成压力
- 本项目仅供学习研究使用，请遵守相关法律法规
- 建议使用 `headless=False` 模式进行调试
