# PROJECT KNOWLEDGE BASE

**Generated:** 2026-04-25
**Commit:** c66807b
**Branch:** main

## OVERVIEW
CNVD 漏洞数据爬虫 — Playwright 模拟登录 cnvd.org.cn，VLM 识别多层验证码，批量下载按周分片的 XML 漏洞文件。

## STRUCTURE
```
./
├── main.py              # 全量业务逻辑（712行）
├── config.py            # 配置常量 + 凭证（34行）
├── requirements.txt     # playwright, openai, Pillow
├── prompt.txt           # 原始开发需求
├── download_record.json # 下载去重记录（gitignored）
├── downloads/           # 当前下载 XML（gitignored）
├── downloads_done/      # 归档 XML（gitignored）
└── logs/                # 运行日志（gitignored）
```

## WHERE TO LOOK
| Task | Location | Notes |
|------|----------|-------|
| 登录流程 | `main.py:L279` `login()` | 含保护验证码 + 登录验证码 |
| 验证码识别 | `main.py:L86` `recognize_captcha()` | 本地 VLM via OpenAI API |
| 下载列表解析 | `main.py:L487` `get_download_list()` | XPath 表格解析 |
| HTTP 下载 | `main.py:L531` `download_file()` | requests + cookie 透传 |
| 配置修改 | `config.py` | URL、凭证、LLM 端点、间隔 |
| 入口 | `main.py:L598` `main()` | `python main.py` |

## CODE MAP
| Symbol | Type | Location | Role |
|--------|------|----------|------|
| `main()` | Function | main.py:598 | 入口编排：登录→获取列表→循环下载→统计 |
| `login()` | Function | main.py:279 | 登录流程（保护验码+表单+登录验码） |
| `handle_captcha_protection()` | Function | main.py:167 | 站点级"验证码保护"页面处理（最多100次重试） |
| `handle_captcha()` | Function | main.py:421 | 下载过程中触发的验证码处理 |
| `recognize_captcha()` | Function | main.py:86 | 图片预处理→VLM识别→后处理提取 |
| `download_file()` | Function | main.py:531 | HTTP下载（检测521/验证码拦截） |
| `CaptchaTriggered` | Exception | main.py:526 | 下载触发验证码时抛出的自定义异常 |
| `config.CREDENTIALS` | Dict | config.py:12 | 登录凭证（**硬编码明文**） |
| `config.LLM_CONFIG` | Dict | config.py:17 | 本地 VLM API 配置 |

## CONVENTIONS
- **日志**: 自定义 `setup_logging()`，DEBUG 级别，同时输出文件和终端
- **进度**: 自定义 `print_progress()`，tqdm 风格进度条，每10个记录日志
- **错误处理**: `CaptchaTriggered` 自定义异常 → 浏览器级重试；通用异常记录日志后继续
- **延迟导入**: `PIL.Image`、`io`、`re` 在函数体内按需导入
- **类型注解**: 函数签名使用 `typing.Optional`，仅签名级别
- **注释**: 中文注释和用户消息
- **导入顺序**: stdlib → 第三方 (`openai`, `playwright`) → 本地 (`config`)

## ANTI-PATTERNS (THIS PROJECT)
- **禁止提交凭证**: `config.py` 含明文邮箱/密码，`.gitignore` 未排除
- **`requests` 未声明**: `download_file()` 中 `import requests` 但不在 `requirements.txt`
- **硬编码 XPath**: 多处 XPath 字符串硬编码在函数体内
- **无测试**: 0 个测试文件，纯手动调试
- **`HEADLESS=False`**: 生产环境应改为有头模式

## UNIQUE STYLES
- 中文日志消息
- 验证码识别后处理含中文标点清理 + 推理前缀剥离（`re.sub(r'^(验证码|识别结果|答案)...')`）
- Playwright `locator()` + `xpath=` 混合使用
- 双通道下载：HTTP 优先（快）→ 521/验证码时回退浏览器处理
- `downloads/` 和 `downloads_done/` 两个目录分离当前/归档数据

## COMMANDS
```bash
# 安装
pip install -r requirements.txt
playwright install chromium

# 运行（需要本地 VLM 服务在 127.0.0.1:8000）
python main.py
```

## NOTES
- 依赖本地部署的 Qwen3.6-35B-A3B-nvfp4 VLM 服务（via OpenAI 兼容 API）
- 验证码有 30 秒超时限制（`CAPTCHA_TIMEOUT=30`）
- 去重依赖 `download_record.json`，删除该文件会重新下载全部
- `requests` 需额外 `pip install requests`，或补充到 `requirements.txt`
- 下载间隔 `DOWNLOAD_INTERVAL=(2,8)` 秒随机，修改可调整反爬策略
