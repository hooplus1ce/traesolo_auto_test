# 06 · Page Object 体系

## 设计原则

1. **业务语义在 page，技术能力在 core/auth/browser**。比如"打开销货统计表"
   是 `SalesReportPage.open()`，而不是测试里手写 `tab.ele(...).click()`。
2. **Fluent 链式 API**：每个动作返回 `self`，让端到端流程读起来像一句中文：
   `SalesReportPage(tab).open().search_by_date(...).bind_vtable()`。
3. **iframe 懒加载**：`BasePage.iframe` 是 `@property`，第一次访问才解析；
   `open_menu` 后会把 `_iframe` 置 `None`，强制下次重新解析（菜单切换会换
   iframe）。
4. **Page 里不放断言**：page 只描述"做什么"，是否成功交给测试用例。

## `BasePage` 提供的能力

| 方法 | 作用 |
|---|---|
| `iframe` | 懒加载的当前 iframe（`get_active_iframe`） |
| `refresh_iframe()` | 强制重取 iframe（菜单切换 / 弹窗后） |
| `open_menu(name)` | 顶部菜单切换；切换前若已开同名 tab，先关再开 |
| `expand_filter_panel()` | 切到"内联模式" → 展开 → 重置过滤区 |
| `click_search()` | 点击 Ant Design 工具栏的搜索按钮 |
| `filter_date_range(label, start, end)` | 按 label 找日期区间，并填入 |
| `wait_table_loaded(timeout=20)` | 等 `vtable-loading` 蒙层消失 |

几个细节：

- `open_menu` 里用 `set.show_trail()` 临时开启鼠标轨迹（用于排错时观察焦点
  路径），结束在 `finally` 里关回去。
- 它会先尝试关闭已存在的同名菜单 tab，避免"多个销货统计表 tab"互相挤位。
- `expand_filter_panel` 里有个 5 次重试循环判断"内联模式"是否选中——这是
  Ant Design 的 select 组件偶尔会吞掉首次点击，硬编码兜底。

## `SalesReportPage`（具体业务页 / 模板）

```python
class SalesReportPage(BasePage):
    MENU_NAME = "销货统计表"
    DATE_FILTER_LABEL = "销货时间"

    def open(self) -> SalesReportPage: ...
    def search_by_date(self, start: str, end: str) -> SalesReportPage: ...
    def bind_vtable(self) -> FastVTableHelper: ...
```

- `__init__` 里就实例化一个 `FastVTableHelper`，但不绑定。
- `bind_vtable()` 才把 helper 绑到当前 iframe，并返回 helper 自身——这样
  测试里就能 `helper = page.bind_vtable()` 一行接上后续断言。

## 新增一个 Page Object 的模板

```python
# src/auto_vtable/pages/foo.py
from __future__ import annotations

from typing import TYPE_CHECKING

from auto_vtable.core import FastVTableHelper
from auto_vtable.pages.base import BasePage

if TYPE_CHECKING:
    from DrissionPage.items import ChromiumTab


class FooPage(BasePage):
    MENU_NAME = "Foo 报表"

    def __init__(self, tab: ChromiumTab) -> None:
        super().__init__(tab)
        self.vtable = FastVTableHelper()

    def open(self) -> FooPage:
        self.open_menu(self.MENU_NAME)
        return self

    # … 业务方法 …

    def bind_vtable(self) -> FastVTableHelper:
        self.vtable.bind(self.iframe)
        return self.vtable
```

然后在 `pages/__init__.py` 里 `from auto_vtable.pages.foo import FooPage`
并加到 `__all__`。

## 反模式

- ❌ 在 page 里 `import httpx`：违反分层；要走 `api/`。
- ❌ 把 `assert` 写到 page 里：page 只描述动作，断言交给测试。
- ❌ 在 page 里固化等待时长（`time.sleep(5)`）：先用
  `iframe.wait.eles_loaded(...)` 这种语义化等待。
- ❌ 在 page 里直接 `iframe.run_js(<JS 字符串>)`：JS 应当沉淀到
  `core/js/*.js`，再让 helper 暴露 Python 方法。

