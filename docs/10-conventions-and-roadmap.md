# 10 · 开发规范与路线图

## 编码规范

- **Python 版本**：`>= 3.14`，新代码可以放心使用最新语法（PEP 695 泛型、
  `match`、`StrEnum` 等）。
- **类型注解**：公共 API 一律带类型；返回 `dict` 时优先使用 `TypedDict`
  描述形状（参见 `core.vtable_helper.CellInfo`）。
- **`from __future__ import annotations`**：每个新模块第一行加上，让运行时
  不再求值类型，循环引用更宽松。
- **字符串引号**：双引号，与 `ruff format` 保持一致。
- **行宽**：100；不强制硬换行（`E501` 在 ruff lint 中被忽略）。
- **`SecretStr`**：所有口令 / token 必须用 `pydantic.SecretStr` 持有，
  仅在最终发请求时调 `get_secret_value()`。
- **JS 模板**：超过 5 行 / 带控制流 / 跨方法复用的 JS 抽到
  `src/auto_vtable/core/js/<name>.js`，用 `_load("name.js")` 注入。

## 包结构守则

1. `core/` 不可反向 import `pages/`、`auth/`、`api/`。
2. `pages/` 不可直接 `import httpx`。
3. 模块 import 必须无副作用——日志 sink、网络请求、浏览器启动都只在
   `configure_logging()` / `new_browser_tab()` / 测试 fixture 这种**显式调用
   点**触发。
4. 凡是会被打包发布的资源（如 JS 模板）都要在 `pyproject.toml` 的
   `[tool.hatch.build.targets.wheel.force-include]` 中声明。

## Git 流程

- 锁文件 `uv.lock` 与依赖一起提交，保证 CI 复现。
- `legacy/` 永远在 `.gitignore` 里；要保留的历史代码请整理后迁入 `src/`。
- 提交前推荐启用 pre-commit：`uv run pre-commit install`。它会跑
  `ruff` + `ruff-format` + 文件级检查 + `ty check`。

## 路线图（来自 README）

- [ ] **接口测试**：在 `tests/api/` 下扩展 `ApiClient` 用法。
- [ ] **CI**：补 GitHub Actions / GitLab CI 配置（先确认平台）。
- [ ] **报告**：Allure / 失败截图自动归档（量级到了再上）。
- [ ] **驱动**：评估迁移到 Playwright（DrissionPage 仍是当前主力）。

本仓库内已经在做的对应基建：

- `tests/conftest.py` 里有失败截图归档（`artifacts/<ts>__<nodeid>.png`），是
  Allure / 富报告的雏形；
- `pyproject.toml` 中已经预装 `playwright>=1.60.0`，但仅作迁移预留，**当前业
  务代码没有任何 Playwright 引用**——切换时再写。

## 常见坑位（FAQ）

**Q: 测试里 `helper.bind(iframe)` 抛 `VTableBindError`，浏览器肉眼看上去 VTable
已经渲染了？**

A: 检查 `fast_bind.js` 里的 `parent[fk].return.return.return.return` 路径——
SCM 前端组件层级若有调整，这条路径就要跟着改。临时排查：在 DevTools 控制台
里手动执行该脚本看具体哪一步取到 undefined。

**Q: `inject_login_cookies` 之后还是显示未登录？**

A: 99% 是 cookie 写到了 about:blank，没传到目标域。`inject_login_cookies`
里已经加了"先 `tab.get(base + path)` 再 `set.cookies` 再 `refresh`"；如果是
自定义流程，记得遵循同样的顺序。

**Q: `classify_cell` 总是返回 `popup-candidate:no-blue`？**

A: 业务侧的可点击文字色不是 `#108ee9` 系蓝，调整 `_is_blue_hex` 的判断阈
值，或在 `classify_cell.js` 里加新的颜色启发式。

**Q: `wait_table_loaded` 一直返回 False？**

A: 加大 timeout；或者检查页面是否换了"加载中"指示器的 CSS class。当前判定
依据是 `div[class*=vtable-loading]`。

**Q: pre-commit 钩子里 `ty` 报错？**

A: 它是 alpha 工具，一段时间内可能不向后兼容。**不影响业务正确性时**可临时
在 `pyproject.toml` 把 `"ty>=..."` 摘掉，或在 `.pre-commit-config.yaml` 里
注释掉对应 hook，等稳定再装回来。

## 欢迎贡献的方向

1. 给更多 SCM 模块写 Page Object，参考 `SalesReportPage` 的模板。
2. 补 `tests/api/`，先以"列表查询 + 详情查看"两个最高频接口为目标。
3. 提供 GitHub Actions / GitLab CI 模板（先发 PR，再讨论 runner 选择）。
4. 把失败截图升级成"截图 + 控制台日志 + DOM 快照"的故障包。

