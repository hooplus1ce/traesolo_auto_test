# A2 · 术语表

按字母顺序整理项目里反复出现、容易混淆的术语。

## A

- **Ant Design (antd)** — SCM 前端使用的 React UI 组件库。本项目里若干页面
  操作（菜单切换、过滤器展开、日历控件）依赖 antd 的 DOM 结构。
- **`AppSettings`** — `pydantic-settings` 的子类，集中管理所有运行期可配置项；
  通过 `from auto_vtable.config import settings` 拿单例。
- **artifacts/** — 测试失败时存放截图的目录；`.gitignore` 忽略，**只在
  CI 上传时使用**。

## B

- **`BasePage`** — 所有 SCM 页面对象的基类，封装菜单导航、过滤器面板、搜索、
  表格加载等待。
- **bind / 绑定** — 调用 `fast_bind.js` 把 VTable 实例挂到 `window._vtable`
  的过程。是后续所有 VTable 操作的前置条件。
- **`BrowserError`** — Chromium 启动失败、找不到可见 tab panel / iframe 时
  抛的异常。

## C

- **`CellInfo`** — `TypedDict`，描述 `classify_cell` 的返回值形状：
  `{ "behavior": str, "editable": bool }`。
- **`Chromium` / `ChromiumTab` / `ChromiumFrame`** — DrissionPage 提供的三个
  对象。`Chromium` 是浏览器；`ChromiumTab` 是单个 tab；`ChromiumFrame` 是
  tab 内的某个 iframe。
- **`classify_cell`** — VTable 单元格的"性格识别"接口，返回是否可点击 / 可编辑
  + 行为分类，是上层业务自动化的关键决策点。

## D

- **DrissionPage** — 当前项目用的浏览器自动化库（v4.2.0b17）。优势是同时支持
  CDP 协议与 requests-like 的 session 模式，缺点是 Beta 版本 API 偶尔变动。
- **ddddocr** — 离线 OCR 库，本项目用它解 SCM 的纯数字验证码，配置
  `set_ranges("0123456789")` 后准确率近乎 100%。

## E

- **`editorManager`** — VTable 内部的编辑器调度器；`edit_cell.js` 通过它的
  `startEditCell / completeEdit` 走完整个编辑生命周期。
- **`.env`** — 本地配置文件；`.gitignore` 排除，模板放在 `.env.example`。

## F

- **`FastVTableHelper`** — 项目核心类，详见 [04 - 核心模块：FastVTableHelper](./04-core-vtable-helper.md)。
- **fibre / React fibre** — React 16+ 的内部协调单元。本项目通过遍历 fibre
  对象拿到 React 组件实例（VTable 的 wrapper 组件），从而触达 VTable 实例。
- **frozen rows / cols** — VTable 的"冻结行 / 冻结列"，类似 Excel 的固定标题。
  `is_visible.js` 在判断单元格是否在视口内时会扣掉这部分。

## H

- **`HL_*`** — 所有环境变量的前缀（"Hoolinks"），由
  `SettingsConfigDict(env_prefix="HL_")` 强制。

## I

- **iframe** — SCM 每个菜单页都嵌在一个 iframe 里，`get_active_iframe()`
  负责把它从 Ant Design tab panel 中取出。
- **`importlib.resources`** — Python 标准库；`vtable_helper.py` 通过它加载
  打包后的 `core/js/*.js` 文件，避免硬编码路径。

## L

- **legacy/** — 历史脚本停放区；不入库、不参与 lint / type / test。
- **loguru** — 日志库；项目通过 `configure_logging()` 单点配置，避免库代码
  在 import 时偷偷写 stderr。
- **`LoginError`** — 登录链路（验证码 / signin / cookie）任一步失败时抛出。

## P

- **Page Object (PO)** — 测试设计模式：把"页面上的可操作语义"封装成类，
  测试代码只调用业务方法。本项目的实现见 `pages/` 目录。
- **popup** — `classify_cell` 中的一类 behavior，描述"点击单元格会弹出业务
  浮层"的场景，靠文字蓝色启发式识别。

## R

- **ruff** — 一并替代 black / isort / flake8 的 Python lint + format 工具。

## S

- **`SecretStr`** — pydantic 提供的字符串类型，repr 时不会泄露原文，必须
  调 `.get_secret_value()` 才能拿明文。本项目用它持有登录密码。
- **scenegraph** — VTable 内部的渲染节点树。`classify_cell.js` 在分析自定义
  单元格颜色时会遍历这棵树。
- **same-origin context** — 设置 cookie 必备的同源上下文；`inject_login_cookies`
  里先 `tab.get(...)` 再 `set.cookies` 就是为了建立这个上下文。

## T

- **`ty`** — Astral 公司在做的 Python 类型检查器（mypy 替代品），目前 alpha
  阶段；本项目把它纳入 pre-commit，但不可用时可临时降级。
- **`TypedDict`** — Python 描述"形状固定的字典"的方式；项目用它表达 JS 返回
  的对象结构（`CellInfo`、`_Overview`、`_XY`）。

## U

- **uv** — 由 Astral 出品的高性能 Python 包管理器；项目所有命令都以
  `uv run ...` 形式包装。
- **`ui_tab`** — pytest fixture，提供共享 Chromium tab；UI 测试通过它的
  存在判定是否需要落失败截图。

## V

- **VTable** — VisActor 出品的 Canvas 数据网格组件，官方仓库见
  [visactor/vtable](https://github.com/visactor/vtable)；本项目所有"网格自动化"
  最终都落到操作它暴露的 JS 实例 API 上。
- **`VTableBindError` / `VTableCellNotFoundError` / `VTableEditError`** — 三种
  类型化失败，分别对应"绑定 / 定位 / 编辑"的失败模式。

