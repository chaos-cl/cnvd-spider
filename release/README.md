# CNVD XML 爬虫

批量下载 [CNVD共享数据](https://www.cnvd.org.cn/shareData/list) 中的XML文件。

基于 Playwright 浏览器自动化 + ddddocr 验证码识别，支持断点续传和反爬验证码自动处理。

## 功能特性

- **自动登录** - 模拟浏览器登录CNVD网站，自动填写账号密码和验证码
- **验证码识别** - 使用ddddocr本地OCR模型，支持中文字符、英文字母、数学运算题
- **反爬处理** - 自动处理保护页面验证码、下载触发的HTTP 521拦截
- **断点续传** - 通过 `download_record.json` 记录已下载文件，中断后自动跳过
- **进度显示** - 实时显示下载进度条和速度统计

## 环境要求

- Python >= 3.12
- Chromium浏览器（由Playwright自动安装）

## 快速开始

### 方式一：使用 uv（推荐）

```bash
# 安装 uv（如未安装）
curl -LsSf https://astral.sh/uv/install.sh | sh

# 克隆项目
git clone <repo-url> cnvd-spider && cd cnvd-spider

# 安装依赖
uv sync

# 安装 Playwright 浏览器
uv run playwright install chromium

# 配置账号密码（编辑 config.py）
# 将 YOUR_EMAIL 和 YOUR_PASSWORD 替换为实际的CNVD账号

# 运行
uv run python main.py
```

### 方式二：使用 pip + venv

```bash
# 创建虚拟环境
python3.12 -m venv .venv
source .venv/bin/activate  # Linux/macOS
# .venv\Scripts\activate   # Windows

# 安装依赖
pip install -r requirements.txt

# 安装 Playwright 浏览器
playwright install chromium

# 配置账号密码（编辑 config.py）
# 将 YOUR_EMAIL 和 YOUR_PASSWORD 替换为实际的CNVD账号

# 运行
python main.py
```

## 配置说明

编辑 `config.py` 进行配置：

```python
# CNVD登录凭证（必改）
CREDENTIALS = {
    "email": "YOUR_EMAIL",
    "password": "YOUR_PASSWORD",
}

# 是否无头模式运行（调试时建议设为 False）
HEADLESS = False

# 下载文件保存目录
DOWNLOAD_DIR = os.path.join(BASE_DIR, "downloads")

# 每页显示条数（避免翻页）
SHARE_DATA_MAX = 600

# 下载间隔（秒），随机取范围内的值
DOWNLOAD_INTERVAL = (2, 8)
```

## 文件说明

```
cnvd-spider/
├── main.py                # 主程序
├── config.py              # 配置文件
├── pyproject.toml         # uv 项目配置
├── requirements.txt       # pip 依赖清单
├── .python-version        # Python 版本
├── .gitignore
├── downloads/             # XML文件下载目录（自动创建）
├── logs/                  # 运行日志目录（自动创建）
└── download_record.json   # 下载记录（断点续传依据）
```

## 运行流程

1. 启动Chromium浏览器，访问CNVD登录页面
2. 如遇到验证码保护页面，自动识别并提交验证码
3. 填写账号、密码和登录验证码完成登录
4. 进入共享数据列表页，解析XML下载链接
5. 逐个下载XML文件，跳过已下载的文件
6. 下载过程中如触发反爬拦截，自动处理验证码后继续

## 验证码识别

使用 ddddocr beta模型进行本地识别，无需GPU或外部API：

| 验证码类型 | 示例 | 识别方式 |
|-----------|------|---------|
| 英文字母 | `H7E5` | 直接OCR识别 |
| 中文字符 | `树木` | 直接OCR识别 |
| 数学运算 | `8x5=?` | OCR识别表达式 → 计算结果 |

识别耗时约 5ms/次。

## 注意事项

- 首次运行建议设置 `HEADLESS = False` 以便观察浏览器行为
- 下载间隔默认 2~8 秒，频率过高可能触发IP封禁
- 如遇IP被禁，更换网络后删除 `download_record.json` 中对应记录重新运行
- 已下载的文件通过 `download_record.json` 跳过，不会重复下载
