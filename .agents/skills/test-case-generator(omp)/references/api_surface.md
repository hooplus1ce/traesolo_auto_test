# API Surface — auto_vtable 项目模块速查

> 在 `eval` 细胞中使用项目模块时，本文档是**首选参考**。所有 import 语句可直接粘贴到 `eval` 中执行。前提：工作目录为项目根目录，`uv sync --extra dev` 已执行。

---

## 1. 配置系统

**文件**: `src/auto_vtable/config.py`

```python
from auto_vtable.config import settings
```

| 属性 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `base_url` | `str` | `"https://demo19-scm.hoolinks.com"` | SCM 系统根地址 |
| `username` | `str` | 必填 | SCM 登录账号 |
| `password` | `SecretStr` | 必填 | SCM 登录密码 |
| `chromium_ini` | `Path` | `./config/dp_configs.ini` | DrissionPage 配置路径 |
| `headless` | `bool` | `False` | 无头模式 |
| `default_timeout` | `float` | `10.0` | 默认超时（秒） |
| `screenshot_on_fail` | `bool` | `True` | 失败自动截图 |
| `record_failures` | `bool` | `False` | 失败保留录像 |
| `trace_enabled` | `bool` | `True` | 全链路追踪 |
| `artifacts_dir` | `Path` | `./artifacts` | 测试产物目录 |
| `max_retry` | `int` | `2` | 最大重试次数 |
| `log_level` | `LogLevel` | `"INFO"` | 日志级别 |
| `log_dir` | `Path` | `./logs` | 日志目录 |

> 环境变量前缀 `HL_`（`HL_BASE_URL`, `HL_USERNAME`, `HL_LOG_LEVEL` 等），`.env` 文件放在项目根目录。

---

## 2. 浏览器工厂

**文件**: `src/auto_vtable/browser/factory.py`

```python
from auto_vtable.browser import new_browser_tab, get_active_iframe, get_browser_for_worker, get_isolated_tab
```

| 函数 | 签名 | 返回值 | 异常 | 说明 |
|------|------|--------|------|------|
| `new_browser_tab` | `(cfg: AppSettings\|None = None)` | `ChromiumTab` | `BrowserError` | 连接 9222 端口 Chrome，返回最新标签页。skill 最常用入口 |
| `get_active_iframe` | `(tab: ChromiumTab, *, timeout: float\|None = None)` | `ChromiumFrame` | `BrowserError` | 获取当前 Ant Design 标签页的 iframe |
| `get_browser_for_worker` | `(worker_id: str, cfg: AppSettings\|None = None)` | `Chromium` | — | 按 xdist worker id 分配独立浏览器实例（并行测试用） |
| `get_isolated_tab` | `(browser: Chromium)` | `ChromiumTab` | — | 从浏览器实例获取干净的隔离标签页 |

**典型用法**:
```python
from auto_vtable.browser import new_browser_tab, get_active_iframe
tab = new_browser_tab()
iframe = get_active_iframe(tab)
```

---

## 3. 认证登录

**文件**: `src/auto_vtable/auth/login.py`

```python
from auto_vtable.auth import fetch_login_cookies, inject_login_cookies
```

| 函数 | 签名 | 返回值 | 异常 | 说明 |
|------|------|--------|------|------|
| `fetch_login_cookies` | `(cfg: AppSettings\|None = None)` | `list[dict[str, str]]` | `LoginError` | ddddocr 识别验证码 + httpx 登录，返回 Cookie 列表 |
| `inject_login_cookies` | `(tab: ChromiumTab, cfg: AppSettings\|None = None)` | `ChromiumTab` | `LoginError` | 获取 Cookie → 设置到 tab → 刷新。**skill 首选一步到位** |

**典型用法**:
```python
from auto_vtable.auth import inject_login_cookies
from auto_vtable.browser import new_browser_tab
tab = new_browser_tab()
inject_login_cookies(tab)
```

---

## 4. VTable Helper

**文件**: `src/auto_vtable/core/vtable_helper.py`

```python
from auto_vtable.core import FastVTableHelper
```

### 构造
```python
helper = FastVTableHelper()  # 初始化，尚未绑定
```

### 方法表

| 方法 | 签名 | 返回值 | 异常 | 说明 |
|------|------|--------|------|------|
| `bind` | `(iframe: ChromiumFrame)` | `None` | `VTableBindError` | 通过 React fiber 绑定 VTable 实例到 `window._vtable` |
| `get_overview` | `()` | `{rowCount, colCount, dataCount}` | `VTableBindError` | 表格概况 |
| `get_all_records` | `()` | `list[Any]` | `VTableBindError` | 全量数据行 |
| `get_cell_value` | `(col: int, row: int)` | `Any` | `VTableBindError` | 单元格显示值 |
| `get_cell_type` | `(col: int, row: int)` | `str` | `VTableBindError` | 单元格类型 |
| `classify_cell` | `(col: int, row: int)` | `CellInfo{behavior, editable}` | `VTableBindError` | 判定单元格交互类型 |
| `is_editable` | `(col: int, row: int)` | `bool` | `VTableBindError` | 是否可编辑（classify_cell 的简化） |
| `is_clickable` | `(col: int, row: int)` | `bool` | `VTableBindError` | 是否可点击 |
| `is_cell_visible` | `(col: int, row: int)` | `bool` | `VTableBindError` | 单元格是否在视口内 |
| `ensure_cell_visible` | `(col: int, row: int)` | `None` | `VTableBindError` | 滚动使单元格可见 |
| `get_cell_viewport_xy` | `(col: int, row: int, scroll_to: bool=True)` | `(int, int)` | `VTableCellNotFoundError`, `VTableBindError` | 获取单元格视口坐标 |
| `click_cell` | `(col: int, row: int, *, double: bool=False, mode: str="actions")` | `None` | — | 单击/双击单元格。`mode="actions"` 用 DrissionPage actions；`mode="js"` 用 JS 派发事件 |
| `double_click_cell` | `(col: int, row: int)` | `None` | — | 双击单元格 |
| `edit_cell` | `(col: int, row: int, new_value: Any, *, commit: bool=True)` | `bool` | `VTableEditError` | 编辑单元格值 |
| `drag_cells` | `(start_col, start_row, end_col, end_row)` | `None` | — | 拖拽选区 |
| `select_cells` | `(ranges: list[dict])` | `None` | — | `select_cells([{"start": {"col":0,"row":0}, "end": {"col":2,"row":3}}])` |
| `get_selected_ranges` | `()` | `list[dict]` | — | 当前选中范围 |
| `get_copy_value` | `()` | `str` | — | 获取复制值 |

### CellInfo 行为值

`classify_cell` 返回的 `behavior` 字段含义：

| behavior 值 | 含义 | 后续操作 |
|------------|------|---------|
| `"none"` | 纯文本单元格，无可交互内容 | 跳过 |
| `"jump"` | 链接，单击跳转 | `click_cell` 单击 |
| `"control:button"` | 按钮控件 | `click_cell` 单击 |
| `"control:checkbox"` | 复选框控件 | `click_cell` 单击 |
| `"control:radio"` | 单选框控件 | `click_cell` 单击 |
| `"control:switch"` | 开关控件 | `click_cell` 单击 |
| `"popup"` | 含蓝色链接样式，双击触发弹窗 | `double_click_cell` |
| `"popup-candidate:invisible"` | 有 customLayout 但不可见 | 截图分析 |
| `"popup-candidate:no-blue"` | 有 customLayout 但非蓝色链接 | 需截图确认 |

---

## 5. JS 模板文件

**目录**: `src/auto_vtable/core/js/`

通过 `FastVTableHelper` 间接使用，无需手动调用。但若需直接执行 JS（如 `iframe.run_js(js_text, args...)`），JS 模板已预加载到以下常量中：

| JS 文件 | 模块变量 | 参数 | 功能 |
|---------|---------|------|------|
| `fast_bind.js` | `FastVTableHelper._JS_FAST_BIND` | 无（脚本自执行） | 绑定 VTable |
| `classify_cell.js` | `FastVTableHelper._JS_CLASSIFY` | `col, row` | 单元格分类 |
| `click_at.js` | `FastVTableHelper._JS_CLICK_AT` | `x, y, double(bool)` | 原生点击 |
| `edit_cell.js` | `FastVTableHelper._JS_EDIT` | `col, row, newValue, commit(bool)` | 编辑单元格 |
| `locate_cell.js` | `FastVTableHelper._JS_LOCATE` | `col, row` | 获取相对坐标 |
| `is_visible.js` | `FastVTableHelper._JS_IS_VISIBLE` | `col, row` | 可见性判断 |

直接调用:
```python
helper._JS_CLICK_AT  # 加载后的 JS 字符串
# 用于 iframe.run_js(helper._JS_CLICK_AT, x, y, True)
```

---

## 6. Page Object

### BasePage

**文件**: `src/auto_vtable/pages/base.py`

```python
from auto_vtable.pages import BasePage
page = BasePage(tab)
```

| 方法 | 签名 | 返回值 | 异常 | 说明 |
|------|------|--------|------|------|
| `__init__` | `(tab: ChromiumTab)` | — | — | 持有 tab，惰性解析 iframe |
| `iframe` | 属性 | `ChromiumFrame` | — | 获取当前 iframe（惰性） |
| `refresh_iframe` | `()` | `ChromiumFrame` | — | 重新解析 iframe |
| `open_menu` | `(menu_name: str)` | `None` | — | 侧边栏导航到指定菜单 |
| `expand_filter_panel` | `()` | `None` | — | 切换内联模式 → 展开筛选 |
| `click_search` | `()` | `None` | — | 点击查询按钮 |
| `filter_date_range` | `(label: str, start: str, end: str)` | `None` | — | 填充日期范围筛选 |
| `wait_table_loaded` | `(*, timeout: float=20.0)` | `bool` | — | 等待表格加载完成（True=成功） |

### SalesReportPage

**文件**: `src/auto_vtable/pages/sales_report.py`

```python
from auto_vtable.pages import SalesReportPage
```

| 方法 | 签名 | 返回值 | 说明 |
|------|------|--------|------|
| `__init__` | `(tab: ChromiumTab)` | — | 初始化 FastVTableHelper |
| `open` | `()` | `SalesReportPage` | 导航到销货统计表（链式） |
| `search_by_date` | `(start: str, end: str)` | `SalesReportPage` | 展开筛选 → 设置日期 → 搜索 → 等待加载 |
| `bind_vtable` | `()` | `FastVTableHelper` | 绑定 VTable 并返回 helper 引用 |

**端到端示例**:
```python
from auto_vtable.auth import inject_login_cookies
from auto_vtable.browser import new_browser_tab
from auto_vtable.pages import SalesReportPage

tab = new_browser_tab()
inject_login_cookies(tab)
page = SalesReportPage(tab).open().search_by_date("2026-06-01", "2026-06-15")
helper = page.bind_vtable()
overview = helper.get_overview()
```

---

## 7. 异常类

**文件**: `src/auto_vtable/exceptions.py`

```python
from auto_vtable.exceptions import (
    AutoVTableError, BrowserError, LoginError,
    VTableError, VTableBindError, VTableCellNotFoundError, VTableEditError,
)
```

| 异常 | 父类 | 触发场景 |
|------|------|---------|
| `AutoVTableError` | `Exception` | 所有本项目异常的基类 |
| `BrowserError` | `AutoVTableError` | 浏览器无法启动/连接/获取 tab/iframe |
| `LoginError` | `AutoVTableError` | OCR 识别失败 / 登录 API 无 Cookie 返回 |
| `VTableError` | `AutoVTableError` | VTable 相关异常基类 |
| `VTableBindError` | `VTableError` | React fiber 找不到 vtableInstance |
| `VTableCellNotFoundError` | `VTableError` | 单元格视口坐标解析失败 |
| `VTableEditError` | `VTableError` | 编辑器生命周期失败 |

---

## 8. 日志

**文件**: `src/auto_vtable/logging.py`

```python
from auto_vtable.logging import configure_logging
```

| 函数 | 签名 | 说明 |
|------|------|------|
| `configure_logging` | `(level=None, *, cfg=None, log_dir=None, rotation="10 MB", retention="7 days", console=True, file=True, error_file=True)` | 安装 loguru sink。无参数调用即可获取默认配置 |

```python
from auto_vtable.logging import configure_logging, logger
configure_logging()  # 默认 INFO 级别
logger.info("VTable bound successfully")
```
