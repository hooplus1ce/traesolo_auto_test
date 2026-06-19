# 运行时适配参考（Runtime Adapter）

> 仅在主 SKILL.md 指引「需要使用浏览器自动化能力」或「当前 agent 工具映射不明确」时才需读取本文件。日常的需求采集、用例生成、Excel 导出**不需要**本文件。

本 skill 的主流程依赖 5 类抽象能力。本文件给出常见 agent 运行时下的具体工具映射，供模型按需查阅。

## 5 类抽象能力

| 能力 ID | 描述 | 必需性 | 触发场景 |
|--------|------|------|---------|
| `CAP_FS_READ` | 读取本地文件（文本/路径列表/二进制元信息） | **必需** | 需求文档、截图路径校验 |
| `CAP_IMAGE_VISION` | 把图片送入视觉模型识别 UI 元素、表格列名、按钮文字 | 强烈推荐 | 用户提供系统截图或 Canvas 表格 |
| `CAP_BROWSER` | 浏览器自动化：打开页面、查看 DOM、截图、点击 | 可选 | 用户希望直接连接目标系统在线分析 |
| `CAP_PYTHON_EXEC` | 执行 Python 代码（生成 Excel） | **必需（导出阶段）** | Phase 4 落地 xlsx |
| `CAP_SHELL` | 执行 Shell / PowerShell / 命令行 | **必需** | 安装依赖、创建目录、文件落盘 |

## 各 Agent 运行时映射

### TRAE Work CN（推荐）

| 能力 | 工具 | 备注 |
|------|------|------|
| `CAP_FS_READ` | `Read` / `Glob` / `LS` / `Grep` / `SearchCodebase` | `SearchCodebase` 适合在仓库内检索旧用例与业务规则 |
| `CAP_IMAGE_VISION` | `Read`（直接传图片绝对路径） | 复杂截图建议用户分块上传 |
| `CAP_BROWSER` | `webapp-testing` skill 或直接 `RunCommand` 启动 Playwright 脚本 | 详见下方「方案 B」 |
| `CAP_PYTHON_EXEC` | `RunCommand`（运行 `python` / `py` 脚本） | **无持久 kernel**，必须把代码写为 `.py` 文件后执行 |
| `CAP_SHELL` | `RunCommand`（PowerShell 环境） | Windows 注意 PowerShell 兼容 |

> **TRAE Work CN 关键差异**：每次 `RunCommand` 是独立进程。Excel 生成代码必须是「一次执行完毕」的脚本，不能依赖跨调用状态。

### omp（oh-my-pi）

| 能力 | 工具 |
|------|------|
| `CAP_FS_READ` | `read` |
| `CAP_IMAGE_VISION` | `read` 基础解码 / `inspect_image` 视觉模型深度分析（默认关闭） |
| `CAP_BROWSER` | `browser`（Puppeteer + CDP attach） |
| `CAP_PYTHON_EXEC` | `eval`（持久 Python kernel） |
| `CAP_SHELL` | `bash` |

### Claude Code / 通用 agent

| 能力 | 典型工具 |
|------|---------|
| `CAP_FS_READ` | `Read` / `View` / `str_replace_editor` |
| `CAP_IMAGE_VISION` | 平台原生多模态上传 |
| `CAP_BROWSER` | 通过 `Bash` 调用 Playwright/Selenium 脚本 |
| `CAP_PYTHON_EXEC` | `Bash` 执行 `python script.py` |
| `CAP_SHELL` | `Bash` |

---

## 浏览器自动化方案

### 方案 A：原生 CDP attach（如 omp `browser`）

目标 Chrome 提前以调试模式启动并开放 CDP 端口：

```bash
# Windows PowerShell
& "C:\Program Files\Google\Chrome\Application\chrome.exe" --remote-debugging-port=9222

# macOS
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222

# Linux
google-chrome --remote-debugging-port=9222 --no-first-run
```

- agent attach 到该实例（而非另起 headless Chromium），操作的是用户真实打开的目标系统
- 端口惯例：`9222`，三处保持一致即可
- 验证：浏览器访问 `http://localhost:9222/json` 看到 JSON 列表

### 方案 B：Playwright 脚本（推荐用于 TRAE Work CN）

无 CDP attach 工具时，通过 `CAP_SHELL` 调用 Playwright。把以下脚本写入临时 `.py` 文件后执行：

```python
# inspect_target.py
from playwright.sync_api import sync_playwright

TARGET_URL = "http://your-system.local/page"
SCREENSHOT_PATH = "page.png"

with sync_playwright() as p:
    browser = p.chromium.launch(headless=False)
    # 或 browser = p.chromium.connect_over_cdp("http://localhost:9222")
    ctx = browser.new_context()
    page = ctx.new_page()
    page.goto(TARGET_URL)
    page.wait_for_load_state("networkidle")

    page.screenshot(path=SCREENSHOT_PATH, full_page=True)

    structure = page.evaluate("""
      () => ({
        title: document.title,
        buttons: [...document.querySelectorAll('button')].map(b => b.innerText.trim()).filter(Boolean),
        labels:  [...document.querySelectorAll('label')].map(l => l.innerText.trim()).filter(Boolean),
        canvases: document.querySelectorAll('canvas').length,
        tables:   document.querySelectorAll('table').length,
      })
    """)
    print(structure)
    browser.close()
```

执行后，截图路径回传给 `CAP_IMAGE_VISION` 解析，DOM 结构 JSON 直接进上下文。

### 方案 C：纯截图分析（兜底）

无任何浏览器自动化能力时，请用户手动截图后通过 `CAP_IMAGE_VISION` 分析。本 skill 全部 4 个阶段都可在此模式下完成。

---

## 浏览器异常处理

| 异常 | 处理 |
|------|------|
| 方案 A 连接失败 | 检查 Chrome 是否以 `--remote-debugging-port=9222` 启动；验证 `http://localhost:9222/json` 可访问 |
| 方案 B 失败 | 检查 Playwright 已安装：`pip install playwright && playwright install chromium` |
| 都失败 | 降级为方案 C（纯截图分析） |

---

## TRAE Work CN 端到端调用范式

```
[Phase 1 — 采集]
  Read(需求文档.md)
  Read(系统截图.png)              → CAP_IMAGE_VISION
  SearchCodebase("收货单 校验")   → 查找业务规则实现
  Grep(pattern="validate_receipt")

[Phase 1 可选 — 在线分析]
  Write(inspect_target.py)
  RunCommand("python inspect_target.py")
  Read(page.png)

[Phase 2/3 — 生成 + 迭代]
  纯对话，无需工具

[Phase 4 — 导出]
  Read(.agents/skills/test-case-generator/references/excel_template.py)
  Write(gen_testcases.py)         → 把模板 + 真实 test_cases 拼到一起
  RunCommand("python gen_testcases.py")
  → 告知用户 .xlsx 完整路径
  DeleteFile(gen_testcases.py)    → 可选清理
```
