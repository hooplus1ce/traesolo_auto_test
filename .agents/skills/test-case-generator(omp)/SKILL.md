---
name: test-case-generator-omp
description: 为 WMS/MOM/ERP 等企业系统迭代生成测试用例（oh-my-pi 专用版）
---

# Test Case Generator Skill (oh-my-pi 优化版)

迭代式企业系统测试用例生成器，为 **WMS / MOM / ERP / SCM** 领域设计。通过多轮对话与用户协作，逐步完善测试用例，最终输出格式化的 Excel 文档。

> ⛔ **生成许可铁律（最高优先级）**：未经用户明确许可（用户说出「导出」「生成 Excel」「可以了」等确认词），**MUST NOT** 擅自执行 `wb.save()` 或任何生成/导出用例文件的动作。探索页面、采集字段、设计大纲均允许自主进行，但**生成用例文件必须等待用户明确指令**。

---

## 0. 可配置变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `ENTERPRISE_PREFIX` | `NB` | 企业名称缩写，用于用例编号前缀。**按实际项目更换，不可硬编码** |
| `DEFAULT_AUTHOR` | `Hooplus1ce` | 默认编写人 |
| `OUTPUT_DIR` | `.` | Excel 文件输出目录 |
| `MODULE_NAME` | 用户指定 | 如 `采购管理_物料申请单`，用于文件命名 |
| `MODULE_LEVEL1` | 用户指定 | **Excel 一级模块列的值**，如「采购管理」 |
| `MODULE_LEVEL2` | 用户指定 | **Excel 二级模块列的值**，如「物料申请单」 |
| `MODULE_PINYIN` | 用户指定 | 二级模块拼音首字母缩写，用于用例编号 |

---

## 0-b. 系统接入配置（SCM 演示系统免登）

> **浏览器连接铁律**：`browser.open()` 时 **MUST** 使用 `app: { cdp_url: "http://localhost:9222" }` 连接用户已打开的 Chrome。**NEVER** 创建无头浏览器。

| 配置项 | 值 |
|--------|-----|
| SCM Admin 入口 | `https://demo19-scm.hoolinks.com/scm-static/scm-admin/scm-admin/#/` |
| SCM 登录页 | `https://demo19-scm.hoolinks.com/meLogin.do` |
| 企业名称 | 诺贝科技（中山）有限公司 |
| 技术栈 | Ant Design Pro + React SPA |
| 表格渲染 | VTable Canvas（`.vtable` 元素） |
| 模块嵌入 | iframe 内嵌旧版 SCM 页面 |

### Cookie 注入免登（1 步，使用项目模块）

在 `eval` 中调用项目模块即可完成免登：

```python
from auto_vtable.auth import inject_login_cookies
from auto_vtable.browser import new_browser_tab
tab = new_browser_tab()
inject_login_cookies(tab)
```

> 详细 API 见 `references/api_surface.md` §认证登录。
> 运行时适配见 `references/drissionpage_adapter.md` §2。
>
> **依赖**：`uv sync --extra dev` 自动安装 `ddddocr / httpx / openpyxl`。NEVER `pip install`。
---

## 1. 工具映射

| 用途 | omp 工具 |
|------|---------|
| 读取文件 | `read` |
| 截图分析 | `read`（基础）/ `inspect_image`（深度） |
| 浏览器自动化 | `browser` — **MUST 连接 port 9222 的 Chrome** |
| 执行 Python | `eval` / `bash`（`uv run python -c`） |
| Shell 命令 | `bash` |

| 用途 | omp 工具 | **项目模块（首选）** |
|------|---------|---------------------|
| DrissionPage 浏览器自动化 | `eval` | `auto_vtable.browser` |
| VTable 绑定与操作 | `eval` | `auto_vtable.core.FastVTableHelper` |
| SCM Cookie 免登 | `eval` | `auto_vtable.auth.inject_login_cookies` |
| 筛选面板/菜单导航 | `eval` | `auto_vtable.pages.BasePage` |
| 日志配置 | `eval` | `auto_vtable.logging.configure_logging` |

> 项目模块在 `eval` 细胞中通过 `from auto_vtable.xxx import yyy` 直接使用。完整 API 参考见 `references/api_surface.md`。

---

## 2. 迭代工作流（4 阶段，不可跳步）

### Phase 1 — 需求采集

- 确认领域和模块（WMS / MOM / ERP / SCM）
- **必须显式向用户确认 DOMAIN，不可从 URL/标题自行推断**
- 按 **输入 → 处理 → 输出** 引导用户描述业务流程
- **【SCM 系统专用】** 用户仅提供模块名称时：执行 Cookie 免登 → 侧边栏进入模块 → 提取 VTable 列定义和样本数据 → 查询报表类模块强制执行 Phase 1-b
- 记录关键业务规则、状态流转节点

**→ 推进条件**：领域模块已确认 + 业务主链路已描述 + 至少 2 条业务规则 + 测试类型已确认。

> 兜底：3 轮追问后仍信息不足 → 生成骨架用例，备注列标注 `[待确认]`。

### Phase 1-b — 筛选区域字段穷尽（查询报表类模块强制）

> MUST 先穷尽筛选区域的所有字段、运算符和下拉选项，再进入 Phase 2。**禁止凭猜测捏造筛选字段或下拉值**。

#### 穷尽步骤

1. **定位活跃 iframe**：通过 `document.querySelector('.ant-tabs-tabpane-active[data-mode="iframe"]')` 找到 iframe（不硬编码 iframe id，每次打开模块 id 会变）。
2. **展开全部筛选字段（3 步）**：
   - 2a. 点击汉堡图标 `.anticon-bars` 打开模式菜单
   - 2b. 在下拉菜单中点击「内联模式」（菜单可能渲染在主页面 body 下而非 iframe 内，两处都查）
   - 2c. 点击「展开▼」按钮（若已是「收起▲」则跳过）
3. **扫描筛选行**：每行 = 字段选择（第 1 个 `.ant-select`）+ 运算符选择（第 2 个）+ 值输入。判断值输入类型：`.ant-calendar-picker` → `date_range`；第 3 个 `.ant-select` → `select_dropdown`；`input[type="text"]` → `text_input`。
4. **穷尽运算符**：点击第 2 个 select 展开下拉读取选项。文本字段=包含/不包含/等于/不等于/为空/不为空/在列表中/不在列表中(含空)；下拉字段=等于/不等于/在列表中/不在列表中(含空)；日期字段=范围(介于)。
5. **穷尽下拉枚举值**：仅 `select_dropdown` 字段需要。点击第 3 个 select 展开下拉收集选项。**每次点击后 MUST 先关闭再点下一个，否则选项串扰**。
6. **检查导出按钮**：点击触发下拉菜单（非悬停），弹出「按自定义列导出」「按导入模板列导出」。
7. **检查可双击下钻的列**：通过 `vt.options.columns` 检查每列的 `customLayout` 函数。有此函数的列可能支持双击交互。**双击坐标必须在单元格左 20% 处**（`x = bounds.x1 + (bounds.x2 - bounds.x1) * 0.2`），因为 `customLayout` 的可交互区域在单元格左侧。
8. **逐列执行双击/单击**：对有 `customLayout` 的列获取单元格坐标后执行模拟双击或单击，观察是否有弹窗或页面跳转。这些交互信息对用例生成有重要价值。
9. **检查弹窗内结构**：弹窗内容为 HTML 表格（非 Canvas），用 DOM 查询提取标题、按钮、列头。

#### 产出物

输出完整的**筛选字段矩阵**：

| 字段名 | 值输入类型 | 可用运算符 | 枚举选项 |
|--------|-----------|-----------|---------|
| （示例）审批状态 | select_dropdown | 等于/不等于 | 审批中、审批通过、审批驳回 |

此矩阵是 Phase 2 用例设计的**唯一数据源**，测试数据 MUST 来自此矩阵。

### Phase 2 — 用例生成

每张用例 **18 个字段**：

| # | 字段 | 要求 |
|---|------|------|
| A | 用例编号 | `{ENTERPRISE_PREFIX}_{MODULE_PINYIN}_{分组字母}{3位数字}`。分组：A=新增、F=筛选查询、E=编辑、P=审批、C=取消、L=转单、B=批量 |
| B | 用例标题 | 动宾结构，简明概括 |
| C | 优先级 | P0=阻塞 / P1=核心 / P2=一般 / P3=低优 |
| D | 验证点 | 简明可验证目标 |
| E | 一级模块 | 如「采购管理」 |
| F | 二级模块 | 如「物料申请单」 |
| G | 测试类型 | 功能/边界值/兼容性/压力 |
| H | 功能 | 新增/查询/修改/审批/… |
| I | 前置条件 | 编号列表，**每条独立完整，禁止「同上」指代** |
| J | 测试步骤 | 编号列表，从 1 开始连续递增 |
| K | 测试数据 | 字段名:值 键值对 |
| L | 预期结果 | 可验证断言，**MUST 经浏览器实际验证后写入** |
| M-R | 测试结果~备注 | M/O/N 初始为空；P=编写人；Q=编写时间；R=备注（非骨架用例保持为空） |

**必须覆盖 4 类场景**：正常流程、异常流程、业务规则验证、数据状态流转。

**→ 推进条件**：至少 1 条 Happy Path + 1 条异常流程 + 编号无重复 + 步骤编号连续。

### Phase 3 — 迭代优化

1. **Markdown 大纲先行**：以表格展示编号、标题、优先级、测试类型、验证点这 5 列。**不得直接导出 Excel**。
2. **逐功能/按钮模拟执行**：所有交互 MUST 通过 `page.mouse.click()` / `page.keyboard.press()` 真实模拟，**禁止 `evaluate(() => el.click())`**。操作前后截图对比。
3. **用户确认后方可导出**：在用户未明确说「导出」「生成 Excel」「可以了」之前，**MUST NOT** 执行 `wb.save()` 等保存逻辑。此规则与文件开头的「生成许可铁律」一致，为最高优先级约束。
4. 根据用户反馈就地修订，保持编号连续，可重复多轮。

**→ 推进条件**：通过 §4 全部 P0 检查项 + **用户口头确认**。

### Phase 4 — Excel 导出

1. 确认 `MODULE_NAME`、`ENTERPRISE_PREFIX`、`DEFAULT_AUTHOR`
2. 组装 `test_cases` 数据与 Excel 模板代码
3. 在 `eval` 或 `bash`（`uv run python`）中执行生成
4. 保存到 `OUTPUT_DIR`，命名：`测试用例_{MODULE_NAME}_{YYYY-MM-DD}.xlsx`

> **异常**：`openpyxl` 未安装 → `uv add openpyxl`；目录不存在 → `os.makedirs(exist_ok=True)`；权限不足 → 降级当前目录。

---

## 3. VTable Canvas 表格操作

> VTable 用 Canvas 渲染，DOM 中无 `<tr>/<td>`。**MUST 优先使用项目 `auto_vtable.core.FastVTableHelper`**。
>
> 完整 API 文档：`references/api_surface.md` §VTable Helper。
> 运行时适配：`references/drissionpage_adapter.md`。
> 底层 JS 模板见 `src/auto_vtable/core/js/`（`fast_bind.js`、`classify_cell.js`、`click_at.js` 等）。

### VTable 实例绑定

在 `eval` 细胞中导入项目模块即可绑定：

```python
from auto_vtable.core import FastVTableHelper
from auto_vtable.browser import get_active_iframe

iframe = get_active_iframe(tab)
helper = FastVTableHelper()
helper.bind(iframe)
```

绑定成功即可通过 `helper` 操作 VTable。详细方法见 `references/api_surface.md` §4。

### 列交互属性检测

`helper.classify_cell(col, row)` 返回 `CellInfo{behavior, editable}`，内部已调用 `core/js/classify_cell.js`。

| behavior 值 | 含义 | 后续操作 |
|------------|------|---------|
| `"none"` | 纯文本，无可交互内容 | 跳过 |
| `"jump"` | 链接，单击跳转 | `helper.click_cell(col, row)` |
| `"control:*"` | 按钮/复选框等控件 | `helper.click_cell(col, row)` |
| `"popup"` | 蓝色链接样式，双击弹出 | `helper.double_click_cell(col, row)` |
| `"popup-candidate:*"` | 有 customLayout 但交互不明确 | 截图确认 |

### 单元格交互

| 操作 | 方法 |
|------|------|
| 单击 | `helper.click_cell(col, row)` — 默认 DrissionPage actions 模式 |
| 双击 | `helper.double_click_cell(col, row)` — 内部使用 `.click().wait(0.05).click()` |
| JS 原生事件 | `helper.click_cell(col, row, mode="js")` — Ant Design hover 状态触发问题 |
| 编辑 | `helper.edit_cell(col, row, new_value, commit=True)` — 通过 EditManager |
| 拖拽 | `helper.drag_cells(fC, fR, tC, tR)` |
| 滚动到单元格 | `helper.ensure_cell_visible(col, row)` |
| 获取视口坐标 | `helper.get_cell_viewport_xy(col, row)` |

### VTable API 速查（FastVTableHelper 方法）

| 方法 | 说明 |
|------|------|
| `helper.get_overview()` | `{rowCount, colCount, dataCount}` |
| `helper.get_all_records()` | 全量原始 JSON 数据 |
| `helper.get_cell_value(col, row)` | 单元格显示值 |
| `helper.get_cell_type(col, row)` | 单元格类型 |
| `helper.classify_cell(col, row)` | `{behavior, editable}` |
| `helper.is_editable(col, row)` | 是否可编辑 |
| `helper.is_clickable(col, row)` | 是否可点击 |
| `helper.is_cell_visible(col, row)` | 是否在视口内 |
| `helper.get_selected_ranges()` | 当前选中范围 |
| `helper.get_copy_value()` | 获取复制值 |

> 完整方法列表见 `references/api_surface.md` §4。如需直接访问底层 JS，`src/auto_vtable/core/js/*.js` 可通过 `iframe.run_js(js_text, args...)` 执行。
---

## 4. 质量管理（强制门禁）

### P0 — 阻塞项（必须 100% 通过）

- [ ] 每张用例有可执行的具体步骤
- [ ] 预期结果可观测/可断言
- [ ] 全批用例同时覆盖正向和负向场景
- [ ] 用例编号全局唯一
- [ ] 操作步骤编号从 1 开始连续递增
- [ ] **每条前置条件为独立完整描述，禁止「同上」「同前」指代**
- [ ] **备注列保持为空**（骨架用例标注待确认项除外）
- [ ] **用户已口头确认用例完整** — 未经确认 MUST NOT 生成 Excel
- [ ] **预期结果经浏览器实际验证** — 涉及 UI 反馈的预期 MUST 通过 `browser` 模拟操作观察后写入，禁止凭经验臆造
- [ ] **前置条件详细描述场景状态** — 写明页面导航路径、当前筛选/数据状态、前置操作完成情况
- [ ] **测试步骤使用纯中文业务语言** — 禁止英文方法名（`getCellValue`、`colCount`）、技术框架名（`VTable`、`fiber`）。统一替换：VTable→「数据表格」、col→「列」、row→「行」、scrollToCell→「滚动到该单元格」
- [ ] 测试类型已标注

### P1 — 重要项

- [ ] 每条用例仅覆盖一个独立场景
- [ ] 测试数据具体化
- [ ] 验证点有明确可验证内容

---

## 5. 异常处理速查

| 异常 | 处理 |
|------|------|
| `openpyxl` 未安装 | `uv add openpyxl` |
| 浏览器连接失败 | 检查 Chrome 以 `--remote-debugging-port=9222` 启动 |
| SCM Cookie 过期 | 重新执行 §0-b Cookie 注入流程 |
| 高级搜索下拉选项串扰 | 每次点击下拉后 MUST 先关闭再点下一个 |
| 图标按钮点击无反应 | 用 CSS 选择器 `.ant-btn-icon-only .anticon-search` 定位，禁止文本匹配 |
| 鼠标点击偏移/弹窗不出现 | 坐标漏掉 iframe 偏移，公式：`absoluteX = iframeOffset.left + iframe内坐标.x` |
| VTable 注入失败 | 检查 `.vtable` 元素存在 → 检查 iframe 上下文 → 尝试 BFS 降级 → 截图+视觉分析 |
| 双击不触发跳转 | MUST 用 `.click().wait(0.03).click()`，禁止 `.click(times=2)` |
| 子标签页切换后 VTable 操作无效 | 切换后 MUST 重新绑定 `window._vtable`（每个子标签页有独立 VTable 实例） |
| VTable 绑定失败（项目模块） | `VTableBindError` | 检查 iframe 上下文。降级 BFS 扫描或 `get_active_iframe` 后重新 `bind()` |
| 浏览器连接失败（项目模块） | `BrowserError` | 检查 `config/dp_configs.ini` 中 `address = 127.0.0.1:9222` |
| 登录失败（项目模块） | `LoginError` | 检查 `.env` 凭据 + 验证码识别。重新调用 `inject_login_cookies()` |
| 单元格编辑失败（项目模块） | `VTableEditError` | 先 `helper.is_editable(col,row)` 确认可编辑 |
| 单元格定位失败（项目模块） | `VTableCellNotFoundError` | 检查行列是否在可见范围，先 `ensure_cell_visible` |

---

## 6. Excel 模板规范

### Sheet 结构

| 要素 | 内容 |
|------|------|
| Sheet 1 | `测试用例` — 18 列，首行蓝色背景 `#4472C4` + 白字加粗 |
| Sheet 2 | `测试数据` — 3 个区域：测试数据配置 / 预置基础字段定义 / 输入设计对照表 |
| 冻结 | Sheet 1 `freeze_panes = "E2"`（前 4 列 + 首行） |
| 边框 | 全单元格细线边框 |

### Sheet 1 列定义（18 列）

A 用例编号 | B 用例标题 | C 优先级 | D 验证点 | E 一级模块 | F 二级模块 | G 测试类型 | H 功能 | I 前置条件 | J 测试步骤 | K 测试数据 | L 预期结果 | M 测试结果 | N 执行人 | O 执行时间 | P 编写人 | Q 编写时间 | R 备注

### 优先级颜色

P0 红底 `#FFD2D2` 深红字 `#9C0006` / P1 橙底 `#FFE8D0` 深橙字 `#9C6500` / P2 黄底 `#FFF5C0` 深黄字 `#806000` / P3 蓝底 `#DCE6F1` 深蓝字 `#1F497D`

### 对齐规则

- **左对齐 + 换行**：B 标题、D 验证点、I 前置条件、J 步骤、K 数据、L 预期结果
- **居中**：其余列

### 最小列宽

A:18 B:42 C:12 D:42 E:18 F:18 G:18 H:12 I:42 J:42 K:42 L:42 M:10 N:10 O:12 P:12 Q:12 R:0

---

## 7. 自检清单

- [ ] `uv add openpyxl` 已执行
- [ ] `browser` 连接 port 9222 的 Chrome（非无头）
- [ ] 用户已确认 `ENTERPRISE_PREFIX` / `DEFAULT_AUTHOR` / `MODULE_NAME`
- [ ] **用户已明确许可生成 Excel**（未许可前 MUST NOT 导出）
- [ ] 输出目录有写入权限
- [ ] `uv sync --extra dev` 已执行（项目依赖就绪）
- [ ] `config/dp_configs.ini` 存在且 `address = 127.0.0.1:9222`
- [ ] `.env` 已配置 `HL_USERNAME` / `HL_PASSWORD` / `HL_BASE_URL`
- [ ] Chrome 已以调试模式启动在 9222 端口
