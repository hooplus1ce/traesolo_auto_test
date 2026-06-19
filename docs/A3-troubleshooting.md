# A3 · 故障排查手册

把日常踩到的坑按"症状 → 原因 → 处理"的模板整理。先在这里查；查不到再去翻
源码或在团队群里 @人。

## 启动 / 配置

### 症状：`pydantic_core._pydantic_core.ValidationError: ... HL_USERNAME ...`

- **原因**：`AppSettings` 把 `username / password` 标成了必填，`.env` 没填。
- **处理**：`Copy-Item .env.example .env`，填完账号；如果 CI 里则注入对应的
  环境变量（**前缀 `HL_`**，如 `HL_USERNAME=xxx`）。

### 症状：`uv sync --extra dev` 报 `ty>=0.0.1a5` 找不到

- **原因**：`ty` 是 Astral alpha 工具，PyPI 镜像有时不同步；或当前 Python
  版本与发行版本不匹配。
- **处理**：临时把 `pyproject.toml` 中 `dev` 列表里的 `"ty>=..."` 注释掉
  并在 `.pre-commit-config.yaml` 里临时禁用 `id: ty`，等 PyPI / 镜像同步好再
  装回来。**不要**把这次改动随便提交。

### 症状：`Chromium started but no active ChromiumTab was returned`

- **原因**：DrissionPage attach 到了一个"脱机"的浏览器（如崩溃后的残留进程），
  `latest_tab` 返回的是 tab id 字符串。
- **处理**：杀掉残留 Chrome 进程；或者删除 `--user-data-dir` 指向的 profile
  目录（在 `config/dp_configs.ini` 里看路径）；再次跑就能正常返回 `ChromiumTab`。

## 登录

### 症状：`LoginError: Captcha request failed: HTTP 502/504`

- **原因**：SCM 后端不稳定 / 网络丢包。
- **处理**：直接重试一次；如果稳定复现，先在浏览器里打开
  `${HL_BASE_URL}/validateCode.json?key=regValidateCode` 验证站点是否可达。

### 症状：`LoginError: Signin succeeded HTTP-wise but issued no cookies`

- **原因**：账号 / 密码 / 验证码三个里至少一个错；SCM 的接口返回 200 但
  不下发 Set-Cookie。
- **处理**：
  1. 打开 `.env` 复核账号密码；
  2. 临时把日志级别降到 `DEBUG`，`logger.debug("Signin payload: {}", payload)`
     会打印接口返回，看 `code/message` 字段；
  3. ddddocr 偶尔识别错（极少），可以重跑或把字符集 `set_ranges` 调宽再缩。

### 症状：cookie 注入完成、但页面仍然显示登录界面

- **原因**：cookie 写到了 about:blank 域；或 SCM 增加了新的鉴权 token。
- **处理**：保证调用顺序是 `tab.get(base + path) → tab.set.cookies(...) → tab.refresh()`。
  自定义流程时不要省略首次 `tab.get`。如果是新增 token，去 DevTools 的 Network
  面板抓 signin 响应，把对应字段也带回来。

## VTable

### 症状：`VTableBindError: Failed to attach VTable instance to window._vtable`

- **原因**：`fast_bind.js` 沿 React fibre 找 `vtableInstance` 失败。
- **处理**：
  1. 在 DevTools Console 里手动跑 `fast_bind.js` 的内容，看具体哪一步取到
     `undefined`；
  2. 调整 `parent[fk].return.return.return.return` 中 `.return` 的层数；
  3. 同步把这次修改追加到 `core/js/fast_bind.js`（**不要**只在测试代码里
     就地 patch）。

### 症状：`classify_cell` 把"明显可点的单据号"识别成 `none`

- **原因**：业务侧给可点击文字用了非蓝色（黄、绿、红）。
- **处理**：放宽 `vtable_helper.py:_is_blue_hex` 的颜色判定，或在
  `classify_cell.js` 里追加新的颜色启发式（建议把启发式集中放在
  `classify_cell.js`，Python 侧只做最后一道判定）。

### 症状：`VTableCellNotFoundError: Cannot resolve viewport rect for cell ...`

- **原因**：`locate_cell.js` 拿 `getCellRelativeRect` 取不到值，通常是
  - 行 / 列已被滚动出虚拟列表的渲染窗口；
  - 单元格被冻结但 `vtable_ele.rect.viewport_location` 还没刷新。
- **处理**：
  1. 调用前先 `helper.ensure_cell_visible(col, row)`；
  2. 检查页面是否在 loading（`wait_table_loaded` 没等够）。

### 症状：`edit_cell` 一直返回 `False`

- **原因**：`getEditor(col, row)` 为空，VTable 认为这一格不可编辑。常见原因：
  - 当前账号无编辑权限；
  - 该列在 schema 里就是只读；
  - 单元格落在合并区 / 聚合行 / 序号列。
- **处理**：先 `helper.is_editable(col, row)` 断言，再 `edit_cell`；如果
  确实需要改不可编辑的格子，应当走业务接口（`api.ApiClient`）而不是 UI。

### 症状：`drag_cells` 没生效 / 结果范围错位

- **原因**：DrissionPage actions 在拖拽时对 `move_to + hold` 之间的延迟敏感。
- **处理**：手动加一段 `iframe.actions.move_to(...).hold().wait(0.2)`，把当前
  的 `wait(0.1)` 适度调大；或改用 `select_cells(ranges)` 直接调 VTable API
  绕开物理拖拽。

## 测试

### 症状：UI 测试报 `Browser unavailable: ...` 直接 skip

- **原因**：`new_browser_tab()` 抛 `BrowserError`，`ui_tab` fixture 转成 skip。
- **处理**：本地确保 Chrome 已启动（或允许 DrissionPage 自启动）；CI 上则需要
  self-hosted runner 装好 Chrome 和 X server / Xvfb。

### 症状：用例失败但 `artifacts/` 没截图

- **原因**：失败发生在 fixture setup 阶段，`ui_tab` 还没创建；或者用例本身
  没用 `ui_tab` fixture。
- **处理**：
  1. 检查用例参数里是否真的写了 `def test_xxx(ui_tab): ...`；
  2. 如果是 setup 失败（比如登录就挂了），可以单独给登录加一个抓包 / 抓
     SCM 响应的 hook，下次 PR 时合入。

### 症状：`pytest --strict-markers` 抱怨 `marker 'foo' is not registered`

- **原因**：自定义了 marker 但没在 `pyproject.toml` 注册。
- **处理**：在 `[tool.pytest.ini_options].markers` 里加一行
  `"foo: 描述"`，再跑一次。

## 工程化

### 症状：pre-commit 钩子在 Windows 下因换行符报错

- **原因**：`end-of-file-fixer` / `trailing-whitespace` 把 `CRLF` 改成 `LF`，
  Git 又把它改回来，循环。
- **处理**：仓库根的 `.gitattributes` 已经把 `*.py` / `*.md` 显式声明为 `LF`；
  本地 `git config core.autocrlf false`，避免 IDE 偷偷改回 `CRLF`。

### 症状：CI 里 ruff 报 `E501 line too long`

- **原因**：项目已经 `ignore = ["E501"]`，但本地 ruff 版本 < 0.7.0 不读
  `pyproject.toml` 中的新字段。
- **处理**：升级 ruff（`uv sync --extra dev` 应该会拉到 `>=0.7.0`），或在
  CI yaml 里 pin 版本。

### 症状：打包后 `core/js` 找不到

- **原因**：忘了在 `pyproject.toml` 里 `force-include`。
- **处理**：检查
  ```toml
  [tool.hatch.build.targets.wheel.force-include]
  "src/auto_vtable/core/js" = "auto_vtable/core/js"
  ```
  这一段是否还在；新增其它资源目录时记得也加进来。

## 求助渠道

1. 先看本附录与 [09 - 异常体系](./09-exceptions.md)；
2. 在 issue tracker 里搜异常文本；
3. 实在拿不准，把日志（带 `HL_LOG_LEVEL=DEBUG`）+ 截图 + 重现步骤一起
   发给团队，**不要只发"挂了 / 跑不通"**。

