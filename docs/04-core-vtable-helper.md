# 04 · 核心模块：FastVTableHelper

`src/auto_vtable/core/vtable_helper.py` 是整个项目最核心的技术能力，**所有
VTable 操作都从这里出发**。它把"读 / 看 / 点 / 编辑 / 拖 / 选"六类操作收敛
到一个对象上，每个操作背后是一段 `core/js/*.js` 模板。

## 类结构

```python
class FastVTableHelper:
    iframe: ChromiumFrame | None
    vtable_ele: ChromiumElement | None

    # 1. 绑定
    bind(iframe)                          # 必须最先调用
    vtable_connection = bind              # 历史别名，兼容老脚本

    # 2. 只读
    get_overview()  -> {rowCount, colCount, dataCount}
    get_all_records()
    get_cell_value(col, row)
    get_cell_type(col, row)

    # 3. 分类（决策点）
    classify_cell(col, row)  -> {behavior, editable}
    is_editable(col, row)
    is_clickable(col, row)

    # 4. 几何
    is_cell_visible(col, row)
    ensure_cell_visible(col, row)
    get_cell_viewport_xy(col, row, scroll_to=True)

    # 5. 点击
    click_cell(col, row, *, double=False, mode="actions" | "js")
    double_click_cell(col, row)

    # 6. 编辑
    edit_cell(col, row, new_value, *, commit=True)  -> bool

    # 7. 拖选
    drag_cells(start_col, start_row, end_col, end_row)

    # 8. 选择
    select_cells(ranges)
    get_selected_ranges()
    get_copy_value()
```

## 绑定（bind）

```python
helper = FastVTableHelper()
helper.bind(iframe)
```

背后做的事（`fast_bind.js`）：

1. 在 iframe 中找 `.vtable` 元素；
2. 顺着 `__reactFiber*` / `__reactInternalInstance*` 把 React fibre 取出来；
3. 沿 `return.return.return.return.stateNode.vtableInstance` 往上爬到 VTable
   实例；
4. 用 `getCellRect` 之类的方法做存在性校验；
5. 把实例挂到 `window._vtable`，后续所有 JS 都直接通过它操作 VTable。

绑定失败抛 `VTableBindError`。

> ⚠️ 这条 fibre 路径是**业务侧 React 树写死的**，SCM 前端如果重构了组件嵌套
> 层级，需要回头改 `fast_bind.js` 里的 `.return.return.return.return`。

## 单元格分类（classify_cell）

这是 VTable 自动化里最棘手的一步：**Canvas 渲染让"按钮"和"普通文本"看起来
一模一样**。`classify_cell.js` 的判断顺序：

1. 通过 `t.getEditor(col, row)` 判断是否可编辑；要排除：
   - 序号列 `isSeriesNumber`
   - 聚合行 `isAggregation`
   - 合并单元格 `vtableMerge`
2. 看 `getCellType` 的返回：
   - `link` 且 `linkJump !== false` → `behavior = "jump"`
   - `button | checkbox | radio | switch` → `behavior = "control:<type>"`
3. 如果有 `customLayout` / `customRender`，把单元格 scenegraph 里的所有
   `text` 节点遍历一遍，把 `attribute.fill` 与 `getCellStyle().color` 做对比；
   - Python 侧用 `_is_blue_hex` 判断是否近似 `#108ee9` 蓝色，是 → 视作
     可点击 popup（这是 SCM 中"可联动单据"的视觉信号）；
   - 其它情况降级为 `popup-candidate:no-blue` 或 `popup-candidate:invisible`。
4. 都没命中 → `behavior = "none"`。

返回值 schema（`CellInfo` TypedDict）：

```python
{"behavior": "jump" | "control:checkbox" | "popup" | "popup-candidate:..." | "none",
 "editable": bool}
```

## 几何与可见性

- `get_cell_viewport_xy(col, row)` = `vtable_ele.rect.viewport_location` + JS
  返回的相对中心点。**输出的是浏览器视口坐标，可直接喂给 DrissionPage actions**。
- `is_cell_visible` 会扣掉冻结行 / 冻结列遮挡的部分，避免点到被遮的列上。
- `ensure_cell_visible` 不可见时调 `vtable.scrollToCell({col,row})`，再 sleep
  100ms 等绘制完成。

## 点击模式

```python
helper.click_cell(col, row)                # 默认 actions：DrissionPage 模拟物理鼠标
helper.click_cell(col, row, mode="js")     # 走 click_at.js，派发 PointerEvent + MouseEvent
helper.click_cell(col, row, double=True)   # 等价 helper.double_click_cell(col, row)
```

什么时候选 `mode="js"`：DrissionPage actions 会触发 Ant Design 的 hover 状态，
某些联动 popup 在 hover 时就会消失，这时强制走 JS 派发能绕开。

## 编辑（edit_cell）

```python
ok = helper.edit_cell(col, row, "new value", commit=True)
```

底层 `edit_cell.js` 直接调 VTable 内部的 `editorManager`：

1. `t.getEditor(col, row)` 判断有无编辑器；
2. `editorManager.startEditCell(col, row)`；
3. `editingEditor.setValue(newValue)`；
4. `commit=True` → `editorManager.completeEdit()`。

返回 `False`（无编辑器）；编辑器生命周期失败抛 `VTableEditError`。

## 拖选与范围

- `drag_cells(sc, sr, ec, er)`：先滚动到起点 → `actions.move_to(...).hold()` →
  滚到终点 → `move_to(...).release()`。中间没有 sleep，依赖 DrissionPage actions
  的内部排程。
- `select_cells(ranges)`：直接调 `vtable.selectCells(...)`，参数是
  `[{start:{col,row}, end:{col,row}}, ...]`，**不会触发选区动画**，适合
  setup 阶段快速定位。
- `get_copy_value()`：调用 `vtable.getCopyValue()`，等价于"按 Ctrl+C 后剪贴板里
  会得到的字符串"，对断言很有用。

## 内部约束

1. `_require_iframe()` 是所有方法的入口闸门，未 bind 直接抛 `VTableBindError`，
   单元测试 `test_helper_requires_bind_before_use` 验证这一点。
2. `vtable_ele` 仅在 `bind` 时取一次；如果页面切换，必须重新 `bind` 而不是
   复用 helper。
3. JS 模板用 `importlib.resources` 加载，**打包时必须把 `core/js` 一起带**——
   `pyproject.toml` 的 `force-include` 已配置；改包结构时别忘了。

