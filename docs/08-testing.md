# 08 · 测试与 CI 约定

## 目录布局

```
tests/
├── conftest.py            # 共享 fixture + 失败截图 hook
├── unit/                  # 不依赖浏览器的纯逻辑测试
│   └── test_smoke.py
└── ui/                    # 标记 @pytest.mark.ui 的浏览器测试
    └── test_browser_smoke.py
```

建议的扩展位置：

- `tests/api/` — HTTP 接口测试（用 `@pytest.mark.api`）。
- `tests/e2e/` — 跨页面端到端流程（用 `@pytest.mark.e2e`）。

## pytest 配置（`pyproject.toml`）

```toml
[tool.pytest.ini_options]
minversion = "8.0"
testpaths = ["tests"]
addopts = ["-ra", "--strict-markers", "--strict-config"]
markers = [
    "ui: UI automation tests (DrissionPage, slow, requires browser)",
    "api: HTTP API tests (fast, no browser)",
    "e2e: end-to-end full-flow tests",
]
```

`--strict-markers` 意味着**写错或没注册的 marker 会直接失败**——新加 marker
要先在 `pyproject.toml` 里注册。

## 共享 fixture（`tests/conftest.py`）

| Fixture | scope | 作用 |
|---|---|---|
| `_configure_logging` | session, autouse | 启动 loguru sink，打印格式统一 |
| `app_settings` | session | 返回 `AppSettings` 单例 |
| `ui_tab` | session | 启动 / attach Chromium，浏览器不可用时自动 `pytest.skip` |
| `_ui_failure_screenshot` | autouse | 仅当用例使用了 `ui_tab` 且失败时，把截图保存到 `artifacts/` |

几点设计选择：

1. **`ui_tab` 故意不在 yield 之后关闭浏览器**——本地工作流希望浏览器跨次复用；
   CI 上要关，请在 CI conftest override 或加 teardown。
2. **`_ui_failure_screenshot` 跳过非 UI 测试**：用 `request.fixturenames` 检
   是否实际使用了 `ui_tab`，避免 unit 测试也走截图路径。
3. 文件名用 `_safe_filename()` 规范化（替换非字母数字字符为 `_`），避免
   Windows 路径非法字符。
4. 失败截图通过自定义 `pytest_runtest_makereport` hook 把 setup/call/teardown
   报告挂到 `item.rep_<phase>` 上，fixture 才能看到失败状态。

## 命令清单

```pwsh
uv run pytest tests/unit                    # 跑全部 unit
uv run pytest tests/ui -m ui                # 跑 UI（要 Chromium）
uv run pytest -m "not ui"                   # 排除 UI 测试
uv run pytest -m api                        # 仅 API（占位，待补充）
uv run pytest -k "test_is_blue_hex"         # 跑特定函数
uv run pytest --maxfail=1 -x                # 第一个失败立刻停
```

并发与报告：

- `pytest-xdist` 已装；可用 `pytest -n auto` 并行（注意 UI 测试共享 `ui_tab`，
  并行时容易撞车，建议只对 unit / api 启用）。
- `pytest-html` 已装；`pytest --html=artifacts/report.html` 出 HTML 报告。

## CI 建议（暂未提供配置文件）

1. 单元 + lint + 类型检查无 GUI 也能跑：
   ```
   uv sync --extra dev
   uv run ruff check .
   uv run ruff format --check .
   uv run ty check
   uv run pytest -m "not ui"
   ```
2. UI / E2E 测试要 self-hosted runner（带 Chromium、能访问 SCM），并提供
   `HL_USERNAME / HL_PASSWORD` 等 secret。
3. 失败时把 `artifacts/` 整个上传成 CI artifact，方便 review 截图。

## 写一个 UI 测试的最小骨架

```python
import pytest

from auto_vtable.auth import inject_login_cookies
from auto_vtable.pages import SalesReportPage


@pytest.mark.ui
def test_sales_report_loads(ui_tab):
    inject_login_cookies(ui_tab)
    page = SalesReportPage(ui_tab).open().search_by_date("2026-06-01", "2026-06-15")
    helper = page.bind_vtable()

    overview = helper.get_overview()
    assert overview["rowCount"] > 0
```

