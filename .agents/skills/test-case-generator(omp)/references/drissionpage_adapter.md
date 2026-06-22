# DrissionPage 运行时适配 — auto_vtable 项目版

> 当 skill 需要浏览器自动化时，**MUST 优先读取本文件**。本文档将 base skill 的 Playwright 方案替换为项目内置的 DrissionPage 方案。日常需求采集、用例生成、Excel 导出不需要本文件。

---

## 前置条件

- Chrome 已以调试模式启动在 `127.0.0.1:9222`（由 `config/dp_configs.ini` 中的 `address` 指定）
- 项目根目录已执行 `uv sync --extra dev`
- `.env` 已配置 `HL_USERNAME`, `HL_PASSWORD`, `HL_BASE_URL`
- 工作目录为项目根目录（即 `traesolo_auto_test/`）

---

## 1. 连接 Chrome（替代手动 CDP）

```python
from auto_vtable.browser import new_browser_tab
tab = new_browser_tab()
# tab 已指向 Chrome 最新标签页
```

无需手动构造 CDP 连接或 `ChromiumOptions`。`config/dp_configs.ini` 自动加载。

---

## 2. Cookie 免登（1 步替代 3 步）

```python
from auto_vtable.auth import inject_login_cookies
from auto_vtable.browser import new_browser_tab

tab = new_browser_tab()
inject_login_cookies(tab)
# 已登录成功，tab 已跳转到 SCM Admin 首页
```

替代手动 3 步流程（OCR → httpx → CDP 注入）。如需要独立获取 Cookie 但不注入，使用 `fetch_login_cookies()`。

---

## 3. 定位活跃 iframe（替代 DOM 查找）

```python
from auto_vtable.browser import get_active_iframe
iframe = get_active_iframe(tab)
```

替代 `document.querySelector('.ant-tabs-tabpane-active[data-mode="iframe"]')` 手动查找。

---

## 4. VTable 绑定（替代手动 JS 注入）

```python
from auto_vtable.core import FastVTableHelper
helper = FastVTableHelper()
helper.bind(iframe)
# 已绑定，window._vtable 可用
```

替代手动执行 `fast_bind.js`。绑定后可直接使用 `helper.get_overview()`、`helper.classify_cell()` 等。

---

## 5. 单元格交互（替代手动 dispatchEvent）

### 判定类型
```python
info = helper.classify_cell(col, row)
if info["behavior"] == "popup":
    helper.double_click_cell(col, row)
elif info["behavior"] == "jump":
    helper.click_cell(col, row)
```

### 单击/双击
```python
# 双击（DrissionPage actions 模式，默认）
helper.click_cell(col, row, double=True)  
# 双击（JS 原生事件模式）
helper.click_cell(col, row, double=True, mode="js")
# 单击
helper.click_cell(col, row)
```

### 编辑单元格
```python
ok = helper.edit_cell(col, row, "新值", commit=True)
if not ok:
    logger.warning(f"单元格 ({col},{row}) 不可编辑或无编辑器")
```

替代 `dispatchEvent(new MouseEvent(...))` 手动构造事件。

---

## 6. 筛选面板操作（替代手动 DOM 扫描）

### 展开筛选面板
```python
from auto_vtable.pages import BasePage
page = BasePage(tab)
page.expand_filter_panel()  # 汉堡菜单 → 内联模式 → 展开
```

替代：
```python
# 手动 3 步（不再需要）
icon = document.querySelector('.anticon-bars')
document.querySelectorAll('.ant-dropdown-menu-item')...
document.querySelectorAll('button')...
```

### 日期范围筛选
```python
page.filter_date_range("销货时间", "2026-06-01", "2026-06-15")
```

### 点击搜索
```python
page.click_search()
page.wait_table_loaded(timeout=20)
```

---

## 7. 筛选字段穷尽（DrissionPage 定位）

> Phase 1-b 需要穷尽筛选区域的字段、运算符和下拉枚举值。

### 定位活跃 iframe 中的 Ant Design 组件

```python
from auto_vtable.browser import get_active_iframe
iframe = get_active_iframe(tab)
```

### 展开全部筛选字段

用 DrissionPage 元素定位替代 DOM 查找：

```python
# 点击汉堡按钮
bars_btn = iframe.ele('.anticon-bars', timeout=3)
bars_btn.click()
time.sleep(0.5)

# 选择「内联模式」
# 菜单可能渲染在 iframe 外的主页面 body 下
try:
    menu_item = iframe.ele('t:span@@tx():内联模式', timeout=1)
    menu_item.click()
except:
    menu_item = tab.ele('t:span@@tx():内联模式', timeout=2)
    menu_item.click()
time.sleep(1)

# 点击「展开」或「收起」
expand_btn = iframe.ele('t:button@@tx():展开', timeout=1)
if expand_btn:
    expand_btn.click()
time.sleep(0.5)
```

### 扫描筛选行

每行包含：第 1 个 select（字段名）+ 第 2 个 select（运算符）+ 值输入。

```python
# 获取所有筛选行
filter_rows = iframe.eles('.legions-pro-quick-filter-row .ant-col-xs-24')

for row in filter_rows:
    selects = row.eles('t:tag:select')  # 所有 select 元素
    if len(selects) >= 2:
        field_name = selects[0].ele('tag:option').text if selects[0].eles('tag:option') else ''
        operator_el = selects[1]
        print(f"字段: {field_name}")
        
        # 穷尽运算符（点击第 2 个 select 展开下拉）
        operator_el.click()
        time.sleep(0.3)
        options = operator_el.eles('tag:option')
        operators = [opt.text for opt in options]
        print(f"  运算符: {operators}")
        operator_el.click()  # 关闭下拉
        
        # 判断值输入类型
        if len(selects) >= 3:
            print(f"  值类型: select_dropdown（需穷尽下拉枚举）")
            # 穷尽枚举值
            value_el = selects[2]
            value_el.click()
            time.sleep(0.3)
            value_options = [opt.text for opt in value_el.eles('tag:option')]
            print(f"  枚举值: {value_options}")
            value_el.click()  # 关闭
        elif row.ele('.ant-calendar-picker'):
            print(f"  值类型: date_range")
        elif row.ele('tag:input'):
            print(f"  值类型: text_input")
```

### 检查导出按钮

```python
export_btn = iframe.ele('t:button@@tx():导出', timeout=2)
if export_btn:
    export_btn.click()  # 触发下拉菜单
    time.sleep(0.5)
    export_options = [opt.text for opt in iframe.eles('.ant-dropdown-menu-item')]
    print(f"导出选项: {export_options}")
    # 点击空白处关闭
    tab.ele('tag:body').click()
```

### 检查 VTable 列可交互性

```python
# 绑定 VTable
helper.bind(iframe)

# 检测每列属性
for col in range(overview["colCount"]):
    info = helper.classify_cell(col, 0)  # 表头行
    print(f"列 {col}: behavior={info['behavior']}, editable={info['editable']}")
```

---

## 8. 端到端示例

```python
# == Eval Cell 1: 配置日志 ==
import sys
sys.path.insert(0, '.')  # 确保项目在 Python path 中
from auto_vtable.logging import configure_logging, logger
configure_logging()
logger.info("开始 SCM 自动化分析")

# == Eval Cell 2: 免登 + 打开模块 ==
from auto_vtable.auth import inject_login_cookies
from auto_vtable.browser import new_browser_tab
from auto_vtable.pages import BasePage

tab = new_browser_tab()
inject_login_cookies(tab)
page = BasePage(tab)
page.open_menu("销货统计表")

# == Eval Cell 3: 绑定 VTable + 获取概况 ==
from auto_vtable.core import FastVTableHelper
from auto_vtable.browser import get_active_iframe

iframe = get_active_iframe(tab)
helper = FastVTableHelper()
helper.bind(iframe)
overview = helper.get_overview()
logger.info(f"VTable 概况: {overview}")

# == Eval Cell 4: 读取数据 ==
records = helper.get_all_records()
logger.info(f"共 {len(records)} 条记录")
if records:
    logger.info(f"第一条: {records[0]}")

# == Eval Cell 5: 检查单元格交互 ==
for c in range(min(5, overview["colCount"])):
    info = helper.classify_cell(c, 1)
    logger.info(f"col={c} → {info}")
```

---

## 9. 异常处理映射

| skill §5 异常场景 | 项目异常类 | 项目处理方式 |
|------------------|-----------|-------------|
| 浏览器连接失败 | `BrowserError` | 检查 `config/dp_configs.ini` 中 `address` 是否为 `127.0.0.1:9222`；Chrome 是否启动 |
| VTable 注入失败 | `VTableBindError` | 检查 iframe 上下文是否正确；尝试 `helper.bind(refresh_iframe())` 重新绑定；降级截图分析 |
| 双击不触发跳转 | — | 切换 `click_cell(col, row, double=True, mode="js")` 为 `mode="js"` 模式 |
| 鼠标点击偏移/弹窗不出现 | `VTableCellNotFoundError` | 坐标已含 iframe 偏移，检查 `get_cell_viewport_xy` 返回值；`ensure_cell_visible` 先滚动 |
| SCM Cookie 过期 | `LoginError` | 重新调用 `inject_login_cookies(tab)` |
| 单元格编辑失败 | `VTableEditError` | 先 `helper.is_editable(col, row)` 确认可编辑；再 `edit_cell` |
| 子标签页切换后 VTable 无效 | `VTableBindError` | 切换后重新 `helper.bind(get_active_iframe(tab))` |

---

## 10. 兜底方案

当 DrissionPage 模块无法正常工作时的备选策略：

| 场景 | 兜底方式 |
|------|---------|
| 项目模块 import 报错 | `uv sync --extra dev` 重新安装依赖 |
| DrissionPage 驱动失败 | 检查 `config/dp_configs.ini`，确保 `address = 127.0.0.1:9222` |
| VTable 实例始终无法绑定 | 截图 → `read` 视觉分析 → 手动提取列标题 |
| 浏览器彻底不可用 | 纯截图分析模式，走 skill §1 的 `read` 工具 |
| 脚本方式备用 | 使用 `bash` 运行 `uv run python script.py` 方式执行自动化 |
