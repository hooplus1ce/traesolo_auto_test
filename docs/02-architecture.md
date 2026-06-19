# 02 · 架构与目录结构

## 分层原则

```
┌──────────────────────────────────────────────┐
│  tests / examples              (业务测试 + 演示)
├──────────────────────────────────────────────┤
│  pages/                        (业务语义层 / Page Object)
├──────────────────────────────────────────────┤
│  core/   auth/   browser/      (技术能力层)
├──────────────────────────────────────────────┤
│  api/                          (HTTP 客户端骨架)
├──────────────────────────────────────────────┤
│  config / exceptions / logging (横切关注点)
└──────────────────────────────────────────────┘
```

硬约束：

1. `core/` **不得**反向 import `pages/` 或 `auth/`。
2. `pages/` **不得**直接 `import httpx`；要走 `api/` 子包。
3. `auth/` 与 `browser/` 各管各的副作用；登录用 httpx，浏览器用 DrissionPage，
   两边只通过 cookie 交换状态。
4. 任何模块 import 时**不应触发副作用**（这就是为什么 `logging.py` 只暴露
   `configure_logging()`，而不是 import 时直接 `logger.add(...)`）。

## 目录结构（按职责注释）

```
auto_vtable/
├── pyproject.toml                # 包定义 + ruff + ty + pytest 配置
├── uv.lock                       # 锁文件，提交入库
├── .env.example                  # 配置模板（真实 .env 不入库）
├── .pre-commit-config.yaml       # ruff + ty + 通用 hooks
├── config/
│   └── dp_configs.ini            # DrissionPage ChromiumOptions ini
├── src/auto_vtable/
│   ├── __init__.py               # 仅导出 __version__
│   ├── config.py                 # AppSettings (pydantic-settings v2)
│   ├── exceptions.py             # AutoVTableError 树
│   ├── logging.py                # configure_logging() — 唯一的 sink 入口
│   ├── core/
│   │   ├── vtable_helper.py      # FastVTableHelper：VTable 操作主体
│   │   └── js/                   # 抽离的 JS 模板（importlib.resources 加载）
│   │       ├── fast_bind.js      # 通过 React fibre 找到 vtableInstance
│   │       ├── classify_cell.js  # 区分 link / control / popup / none
│   │       ├── locate_cell.js    # 单元格中心坐标
│   │       ├── is_visible.js     # 是否在 canvas 视口内（含冻结行列）
│   │       ├── edit_cell.js      # 通过 EditManager 修改值
│   │       └── click_at.js       # JS 层派发原生点击事件
│   ├── auth/
│   │   └── login.py              # ddddocr 解码 + httpx 登录 + cookie 注入
│   ├── browser/
│   │   └── factory.py            # new_browser_tab / get_active_iframe
│   ├── api/
│   │   └── client.py             # ApiClient（context-managed httpx）
│   └── pages/
│       ├── base.py               # BasePage：菜单、过滤、加载等待
│       └── sales_report.py       # SalesReportPage：销货统计表流程
├── examples/
│   └── demo_vtable.py            # 端到端跑通示例
├── tests/
│   ├── conftest.py               # ui_tab fixture + 失败截图 hook
│   ├── unit/                     # 不需要浏览器
│   └── ui/                       # 需要 @pytest.mark.ui
├── docs/                         # 本 wiki
└── legacy/                       # 历史脚本（gitignored）
```

## 数据 / 控制流（一次典型 UI 用例）

```text
pytest 启动
  └── conftest._configure_logging()         # loguru sink
      └── ui_tab fixture
          └── browser.new_browser_tab()      # 读 config/dp_configs.ini
              └── Chromium attach @ 127.0.0.1:9229

测试函数
  └── auth.inject_login_cookies(tab)        # ddddocr -> httpx -> set cookies
  └── pages.SalesReportPage(tab)
        .open()                             # BasePage.open_menu("销货统计表")
        .search_by_date(start, end)         # expand_filter_panel + filter_date_range + click_search + wait_table_loaded
        .bind_vtable()                      # FastVTableHelper.bind(iframe)
  └── helper.classify_cell / edit_cell / drag_cells / ...
      └── iframe.run_js(<.js 模板>)         # core/js/*.js
```

## 命名约束（来自 ruff 配置）

- 行宽 100；不强制换行（`E501` ignored）。
- 启用规则：`E W F I B UP SIM RUF TID`。
- 字符串：`double` 引号（与 `ruff format` 一致）。
- `tests/**` 允许 `assert False`。

