# CNVD XML 爬虫设计文档

## 概述

开发一个基于 Playwright 的爬虫程序，从 CNVD（国家信息安全漏洞共享平台）下载共享数据 XML 文件。网站有严格的反爬机制（登录验证码、下载触发验证码拦截），需要模拟浏览器行为并通过本地大模型识别验证码。

## 项目结构

```
cnvd-spider/
├── main.py              # 主脚本，包含所有功能逻辑
├── config.py            # 配置常量（URL、账号、模型参数等）
├── requirements.txt     # 依赖：playwright, openai
├── downloads/           # XML文件下载目录
├── logs/                # 日志目录
├── download_record.json # 下载状态记录
└── prompt.txt           # 原始需求文档
```

## 核心流程

```
main()
  ├─ 1. 初始化Playwright浏览器（headful模式）
  ├─ 2. login(page) — 登录（含验证码识别）
  ├─ 3. get_download_list(page) — 获取XML下载链接列表
  ├─ 4. 遍历下载列表
  │    ├─ 检查 download_record.json，跳过已下载文件
  │    ├─ 随机间隔（2-8秒）
  │    ├─ 下载文件 → 保存到 downloads/
  │    ├─ 检测验证码拦截 → handle_captcha(page) 处理
  │    └─ 更新 download_record.json
  └─ 5. 关闭浏览器，输出统计信息
```

## 模块设计

### login(page)

1. 导航到登录页 `https://www.cnvd.org.cn/user/login`
2. 截取验证码图片
3. 调用 `recognize_captcha()` 识别验证码
4. 填入邮箱、密码、验证码，提交表单
5. 检测页面是否跳转到首页，判断登录是否成功
6. 登录失败则重试（重新识别验证码）

### get_download_list(page)

1. 导航到 `https://www.cnvd.org.cn/shareData/list?max=600`
2. 调用 `detect_captcha(page)` 检测是否被验证码拦截
3. 若被拦截，调用 `handle_captcha(page)` 处理后重新导航
4. 使用 XPath `/html/body/div[4]/div[1]/div/div[2]/table/tbody` 定位表格
5. 遍历表格提取所有 XML 文件的下载链接和文件名
6. 返回下载列表

### download_file(page, url, filename)

1. 触发文件下载（浏览器下载事件）
2. 检测响应是否为验证码拦截页面（HTTP 521）
3. 若被拦截，调用 `handle_captcha(page)` 处理后重试
4. 保存文件到 `downloads/` 目录
5. 更新 `download_record.json`

### detect_captcha(page)

检测逻辑（满足任一条件即为验证码页面）：
- HTTP 响应状态码为 521
- 页面包含 `captcha.png` 相关元素
- 页面文本包含"验证码保护"

### handle_captcha(page)

1. 检测验证码类型（图片验证码）
2. 截取验证码图片
3. 调用 `recognize_captcha()` 识别
4. 填入验证码并提交
5. 验证是否通过，失败则无限重试直到成功

### recognize_captcha(image_bytes)

调用本地 Qwen 模型识别验证码。

**统一 Prompt：**
```
请识别这张验证码图片。验证码可能是以下类型之一：
1. 中文字符
2. 英文字母
3. 数学四则运算题（需要计算结果）

请仔细识别后，只输出验证码的最终内容。
如果是数学运算题，请输出计算后的数字结果。
不要输出任何解释或其他文字。
```

**技术细节：**
- 图片转 base64 发送给模型
- 使用 OpenAI SDK 调用 `http://127.0.0.1:8000/v1`
- 模型：`Qwen3.6-35B-A3B-nvfp4`
- API 请求 timeout：25秒（留5秒余量填入验证码）
- 验证码有效期30秒

## 状态记录

### download_record.json 结构

```json
{
  "last_update": "2026-04-25T10:30:00",
  "records": [
    {
      "filename": "CNVD-2024-00123.xml",
      "url": "/shareData/download/xxx",
      "download_time": "2026-04-25T10:30:00",
      "status": "success"
    }
  ]
}
```

- 每次下载成功后追加记录
- 重新运行时读取已有 `filename` 集合，跳过已下载文件
- 支持增量更新：后续运行只下载新出现的XML文件

## 日志设计

- 目录：`logs/`
- 命名：`cnvd_spider_YYYYMMDD_HHMMSS.log`
- 级别：DEBUG/INFO/WARNING/ERROR
- 进度提示格式：`处理中... 45/523 [8.6%] 速度: 0.12file/s`
- 关键记录点：登录成功/失败、验证码识别结果、下载进度、错误信息

## 运行统计

程序结束时输出：
```
本次运行统计:
  新下载: 120 个文件
  跳过(已存在): 403 个文件
  总耗时: 15分30秒
  验证码触发: 5 次
```

## 依赖

```
playwright
openai
```

## 配置项

| 配置项 | 值 | 说明 |
|--------|-----|------|
| HEADLESS | False | 无头模式开关，调试阶段设为False（显式运行），开发完成后可设为True |
| CNVD_BASE_URL | https://www.cnvd.org.cn | 站点根地址 |
| SHARE_DATA_MAX | 600 | 列表页每页条数 |
| LLM base_url | http://127.0.0.1:8000/v1 | 本地模型API地址 |
| LLM model | Qwen3.6-35B-A3B-nvfp4 | 验证码识别模型 |
| LLM timeout | 25秒 | API请求超时 |
| DOWNLOAD_INTERVAL | 2-8秒 | 下载随机间隔 |
| 验证码有效期 | 30秒 | 网站限制 |

## 关键决策

1. **单脚本 + 模块化函数**：项目规模可控，不需要多文件分层
2. **JSON 文件记录状态**：数据量仅500+条，JSON足够
3. **Playwright sync API**：单线程足够，调试直观
4. **HEADLESS 可配置**：调试阶段使用显式模式（False），稳定后切换无头模式（True）
5. **统一Prompt**：一种prompt覆盖三种验证码类型，简化逻辑
6. **验证码无限重试**：确保不遗漏文件
