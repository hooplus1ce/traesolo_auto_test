# A1 · JS 模板速查

`src/auto_vtable/core/js/` 下的 6 个 JS 文件是整个 VTable 自动化的真正"内核"。
本附录把每段脚本的入参、返回值、副作用收集成一张表，方便排查时快速对应。

所有脚本都通过 `iframe.run_js(<source>, *args)` 执行，参数从 JS 的全局
`arguments` 读取。

## fast_bind.js

| 项 | 内容 |
|---|---|
| 入参 | 无 |
| 返回值 | `bool` — 绑定成功返回 `true`；失败返回 `false` |
| 副作用 | 把 VTable 实例挂到 `window._vtable` |
| 调用方 | `FastVTableHelper.bind(iframe)` |

脆弱点：`parent[fk].return.return.return.return.stateNode.vtableInstance`
这条 React fibre 路径与 SCM 前端组件嵌套层数强耦合。前端层级一旦变化，需要
同步修改这条 `.return.*` 链。

## classify_cell.js

| 项 | 内容 |
|---|---|
| 入参 | `arguments[0]=col`, `arguments[1]=row` |
| 返回值 | `{ behavior, editable }` 或 `null` |
| 副作用 | 无 |
| 调用方 | `FastVTableHelper.classify_cell(col, row)` |

`behavior` 可能值（首层）：

- `"none"` — 无可点击 / 无编辑器；
- `"jump"` — 类型为 `link` 且未禁用 `linkJump`；
- `"control:button" | "control:checkbox" | "control:radio" | "control:switch"`；
- `{ hint: "popup-candidate", fill, cfg, visible }` — 自定义渲染的疑似可点击
  文字；Python 侧再调用 `_is_blue_hex` 判定是否升级为 `"popup"`，否则降级为
  `"popup-candidate:no-blue"` / `"popup-candidate:invisible"`。

`editable` 已经排除了序号列、聚合行、合并单元格三类不可编辑场景。

## locate_cell.js

| 项 | 内容 |
|---|---|
| 入参 | `col`, `row` |
| 返回值 | `{ x, y }`（相对 `.vtable` 的中心点）或 `null` |
| 副作用 | 无 |
| 调用方 | `FastVTableHelper.get_cell_viewport_xy(col, row)` |

脚本同时兼容 `rect.left/top/right/bottom`、`rect.x1/y1/x2/y2`、
`rect.bounds.*` 三套字段名，以适配不同版本 VTable。

## is_visible.js

| 项 | 内容 |
|---|---|
| 入参 | `col`, `row` |
| 返回值 | `bool` — 是否完整地落在 canvas 视口内 |
| 副作用 | 无 |
| 调用方 | `FastVTableHelper.is_cell_visible(col, row)` |

计算时会减去冻结列宽 / 冻结行高，避免被冻结区域遮挡的单元格被误判为可见。
`tol = 1` 像素的容差用来吸收 `devicePixelRatio` 的舍入误差。

## edit_cell.js

| 项 | 内容 |
|---|---|
| 入参 | `col`, `row`, `newValue`, `commit (bool)` |
| 返回值 | `{ ok: true }` 或 `{ ok: false, reason }` |
| `reason` 取值 | `"no-vtable"` / `"no-editor"` / `"start-failed"` |
| 副作用 | 通过 VTable `editorManager` 改一个单元格的值 |
| 调用方 | `FastVTableHelper.edit_cell(col, row, value, commit=True)` |

Python 侧：`reason="no-editor"` 视为软失败（返回 `False`），其它 reason 抛
`VTableEditError`。

## click_at.js

| 项 | 内容 |
|---|---|
| 入参 | `x`, `y`（视口坐标，单位 px）, `double (bool)` |
| 返回值 | `bool` — 是否找到 `elementFromPoint` 命中元素 |
| 副作用 | 在该元素上派发 `pointerdown/up`、`mousedown/up`、`click`，可选 `dblclick` |
| 调用方 | `FastVTableHelper.click_cell(col, row, mode="js")` |

设计动机：DrissionPage actions 会先把鼠标挪过去，触发 Ant Design 的 hover
状态；少数浮层（联动 popup、滑过即关的 tooltip）就此消失。改用 JS 派发原生
事件能跳过 hover 这一帧。

## 全局约定

- **`window._vtable` 必须存在**：所有脚本都假设 `bind` 已经成功；调用方不要
  跳过 `FastVTableHelper.bind`。
- **错误捕获**：脚本里所有 `try { ... } catch (e) {}` 都是**意图性吞错**，
  目的是在 VTable API 路径变化时**降级到 fallback**，不是隐藏 bug。排查时可在
  本地把 catch 内补一行 `console.error(e)` 临时观察。
- **不要用 `await`**：DrissionPage 的 `run_js` 不等异步结果。需要异步用
  `Promise` 包装并配合 DrissionPage 的异步 API（项目目前没用到）。

