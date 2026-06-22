# VTable 复选框（Checkbox）交互操作技能

## 1. 概述

本项目所操作的 SCM 系统中，物料申请单、采购订单等列表页面均使用 VTable 渲染表格。
第一列为复选框列（`_vtable_checkbox`），用于行选中 → 触发「审批」「退回」「取消」「生成采购订单」等操作。

选中行的前提是：**复选框被勾选后，React 组件的 `_styledSelectionRows` 状态被更新**，操作按钮才可点击。

---

## 2. VTable 实例绑定

所有操作前提：获取 `window._vtable` 指向真实的 VTable 实例。

### 2.1 快速绑定（推荐）

通过 React Fiber 绝对路径直达：

```js
function bindVTable() {
  const el = document.querySelector('.vtable');
  if (!el || !el.parentElement) return false;
  const fk = Object.keys(el.parentElement).find(
    k => k.startsWith('__reactFiber') || k.startsWith('__reactInternalInstance')
  );
  if (!fk) return false;
  try {
    // 4层 .return 直达 React 包装组件 → vtableInstance
    const instance = el.parentElement[fk].return.return.return.return.stateNode.vtableInstance;
    if (instance && typeof instance.getCellRect === 'function') {
      window._vtable = instance;
      return true;
    }
  } catch(e) {}
  return false;
}
```

### 2.2 BFS 降级方案

当快速直连路径因 VTable 版本升级而失效时，使用 BFS 全树扫描：

```js
function bindVTableBFS() {
  const el = document.querySelector('.vtable');
  if (!el) return false;
  let cur = el.parentElement;
  let fiberKey = null;
  while (cur) {
    fiberKey = Object.getOwnPropertyNames(cur).find(
      k => k.startsWith('__reactInternalInstance') || k.startsWith('__reactFiber')
    );
    if (fiberKey) break;
    cur = cur.parentElement;
  }
  if (!fiberKey) return false;
  // BFS 遍历 fiber 树寻找 vtableInstance
  const queue = [{ node: cur[fiberKey] }];
  const visited = new Set();
  let head = 0;
  while (head < queue.length) {
    const { node } = queue[head++];
    if (!node || visited.has(node)) continue;
    visited.add(node);
    if (node.stateNode && node.stateNode.vtableInstance) {
      window._vtable = node.stateNode.vtableInstance;
      return true;
    }
    if (node.child) queue.push({ node: node.child });
    if (node.sibling) queue.push({ node: node.sibling });
    if (node.return) queue.push({ node: node.return });
  }
  return false;
}
```

---

## 3. 复选框操作 API

### 3.1 方法一：VTable 官方 API（推荐首选）

```js
// 选中第 row 行的复选框（col=0）
window._vtable.setCellCheckboxState(0, row, true);

// 取消选中
window._vtable.setCellCheckboxState(0, row, false);

// 选中多行
rows.forEach(r => window._vtable.setCellCheckboxState(0, r, true));

// 检查状态
const state = window._vtable.getCellCheckboxState(0, row); // true/false

// 全选（点击表头复选框）
window._vtable.setCellCheckboxState(0, 0, true);
```

### 3.2 方法二：PointerEvent 物理模拟

当 VTable API 需要配合 React 事件链时，通过 Canvas 坐标派发 PointerEvent：

```js
function clickCheckbox(row) {
  const vt = window._vtable;
  const col = 0; // checkbox 所在列
  const rect = vt.getCellRelativeRect(col, row);
  const canvas = document.querySelector('.vtable canvas');
  const canvasRect = canvas.getBoundingClientRect();
  const cx = canvasRect.left + rect.left + rect.width / 2;
  const cy = canvasRect.top + rect.top + rect.height / 2;

  // 发送完整 PointerEvent 事件序列
  [
    { type: 'pointerdown', props: { pointerType: 'mouse', pointerId: 1, isPrimary: true, button: 0, buttons: 1 } },
    { type: 'mousedown',   props: { button: 0, buttons: 1 } },
    { type: 'pointerup',   props: { pointerType: 'mouse', pointerId: 1, isPrimary: true, button: 0, buttons: 0 } },
    { type: 'mouseup',     props: { button: 0, buttons: 0 } },
    { type: 'click',       props: { button: 0, buttons: 0 } }
  ].forEach(evt => {
    canvas.dispatchEvent(new PointerEvent(evt.type, {
      clientX: cx, clientY: cy, bubbles: true, cancelable: true, ...evt.props
    }));
  });
}
```

### 3.3 方法三：直接触发 React 事件链

```js
function triggerCheckboxEvent(row, checked) {
  const vt = window._vtable;
  const record = vt.records[row];

  // 1. 更新 records 中的 checkbox 状态
  record._vtable_checkbox = checked;

  // 2. 获取 React 组件实例
  const el = document.querySelector('.vtable');
  const fk = Object.keys(el.parentElement).find(
    k => k.startsWith('__reactInternalInstance') || k.startsWith('__reactFiber')
  );
  let inst = el.parentElement[fk];
  for (let i = 0; i < 4 && inst; i++) inst = inst.return;
  const reactComponent = inst?.stateNode;

  // 3. 通过 store 选中行
  if (reactComponent && reactComponent.store) {
    // 触发 React 组件的事件
    reactComponent.triggerSelectionChange?.();
    reactComponent.applySelectionStyle?.();
  }

  // 4. 找到 VTable 的 checkbox_state_change 监听器并触发
  const ld = vt.listenersData?.listenerData;
  if (ld) {
    for (const k of Object.keys(ld)) {
      const listener = ld[k];
      if (listener.type === 'checkbox_state_change') {
        listener.listener({
          col: 0,
          row: row,
          checked: checked,
          field: '_vtable_checkbox',
          originData: record
        });
      }
    }
  }
}
```

---

## 4. 验证选中状态

```js
// 方式1：检查 records 数据
const records = window._vtable.records;
const isChecked = records[row]._vtable_checkbox; // true/false

// 方式2：检查 VTable 状态
const state = window._vtable.getCellCheckboxState(0, row); // true/false

// 方式3：检查 React 组件状态
function getSelectedRowKeys() {
  const el = document.querySelector('.vtable');
  const fk = Object.keys(el.parentElement).find(
    k => k.startsWith('__reactInternalInstance')
  );
  let inst = el.parentElement[fk];
  for (let i = 0; i < 4 && inst; i++) inst = inst.return;
  const rows = inst?.stateNode?._styledSelectionRows;
  return rows ? Object.keys(rows) : [];
}
```

---

## 5. 完整操作流程

### 5.1 筛选 → 搜索 → 选中 → 操作

```
1. 点击「搜索」按钮 → 数据加载到 VTable
2. 绑定 VTable 实例 → window._vtable
3. 选中行 → setCellCheckboxState / PointerEvent
4. 验证选中 → getCellCheckboxState
5. 执行操作 → 点击「审批」「生成采购订单」等按钮
6. 关闭消息通知 → ant-message-notice-close / ant-notification-notice-close
```

### 5.2 关闭消息通知

```js
// 关闭 ant-message 通知
document.querySelectorAll('.ant-message-notice-close')
  .forEach(b => b.click());

// 关闭 ant-notification 通知
document.querySelectorAll('.ant-notification-notice-close')
  .forEach(b => b.click());

// 强制移除 DOM 节点（备用）
document.querySelectorAll('.ant-message-notice, .ant-notification, .ant-notification-notice')
  .forEach(n => n.remove());
```

### 5.3 消息/通知内容获取（用于分析）

```js
// 获取消息文本内容后关闭
document.querySelectorAll('.ant-message-notice').forEach(m => {
  const text = m.innerText;
  // 分析 text，决定后续操作
  m.querySelector('.ant-message-notice-close')?.click();
});

document.querySelectorAll('.ant-notification-notice').forEach(n => {
  const text = n.innerText;
  // 分析 text（如"请输入查询条件后再查询"），决定后续操作
  n.querySelector('.ant-notification-notice-close')?.click();
});
```

---

## 6. 筛选条件设置

### 6.1 下拉选择器操作

```js
// 1. 点击字段选择器触发下拉
const allSelects = document.querySelectorAll('.ant-select');

// 字段选择器（第0/4/8/12...组，index 0 开始）
// 操作符选择器（第1/5/9/13...组，index 1 开始）
// 值选择器（第2/6/10/14...组，index 2 开始）

// 点击展开
const fieldSelect = allSelects[index];
fieldSelect.querySelector('.ant-select-selection')?.click();

// 搜索字段（如果下拉支持搜索）
const searchInput = fieldSelect.querySelector('.ant-select-search__field');
if (searchInput) {
  searchInput.value = '商品名称';
  searchInput.dispatchEvent(new Event('input', { bubbles: true }));
}

// 选择选项
document.querySelectorAll('.ant-select-dropdown-menu-item').forEach(item => {
  if (item.innerText.trim() === '不包含') item.click();
});

// 输入文本值
const input = document.querySelector('input.ant-input.ant-input-sm');
if (input) {
  input.value = 'ZZZZ';
  input.dispatchEvent(new Event('input', { bubbles: true }));
  input.dispatchEvent(new Event('change', { bubbles: true }));
}
```

### 6.2 搜索按钮点击

```js
// 方法1：直接点击按钮
const searchIcon = document.querySelector('i.anticon-search');
if (searchIcon) searchIcon.closest('button').click();

// 方法2：通过 React 组件（搜索后可重新绑定 VTable）
const bindResult = bindVTable(); // 搜索后 VTable 实例可能重建
```

---

## 7. 已探明的筛选字段和 Tab

### 7.1 筛选字段（23组，每组3个下拉/输入）

| 组索引 | 字段名 | 操作符 | 值类型 |
|--------|--------|--------|--------|
| 0 | 关联单号 | 包含/不包含/等于/不等于/为空/不为空 | 文本输入 |
| 1 | 需求单号 | 同上 | 文本输入 |
| 2 | 申请单号 | 同上 | 文本输入 |
| 3 | 商品名称 | 同上 | 文本输入 |
| 4 | 托工类型 | 同上 | 下拉选择 |
| 5 | 中类名称 | 同上 | 文本输入 |
| 6 | 商品识别码 | 同上 | 文本输入 |
| 7 | 商品型号 | 同上 | 文本输入 |
| 8 | 单位 | 同上 | 文本输入 |
| 9 | 需求数量 | 等于/不等于/大于/小于/介于 | 数字输入 |
| 10 | 已采购数量 | 同上 | 数字输入 |
| 11 | 商品采购方式 | 等于/不等于 | 下拉选择 |
| 12 | 需交付日期 | 介于/等于 | 日期范围选择 |
| 13 | 创建时间 | 介于/等于 | 日期范围选择 |
| 14 | 审批状态 | 等于/不等于 | 下拉选择 |
| 15 | 审批人 | 包含/不包含 | 文本输入 |
| 16 | 预设仓库 | 包含/不包含 | 下拉选择 |
| 17 | 供应商名称 | 包含/不包含 | 文本输入 |
| 18 | 供应商编码 | 包含/不包含 | 文本输入 |
| 19 | 当前核价 | 等于/不等于/大于/小于/介于 | 数字输入 |

### 7.2 Tab 维度（4个）

- **待采购**: statusText = 空（审批状态为空的记录）
- **已转单**: 已转采购/托工单的记录
- **已取消**: 已取消的记录
- **汇总**: 所有记录

---

## 8. 消息通知类型

| 类型 | CSS 选择器 | 关闭方式 |
|------|-----------|---------|
| ant-message | `.ant-message-notice` | `.ant-message-notice-close` 点击 |
| ant-notification | `.ant-notification-notice` | `.ant-notification-notice-close` 点击 |
| 弹窗（Modal） | `.ant-modal-content` | Escape 键 / 关闭按钮 / `返 回` 按钮 |

---

## 9. 常见错误处理

| 错误文本 | 原因 | 解决 |
|---------|------|------|
| "请输入查询条件后再查询" | 搜索无筛选条件 | 设置至少一个筛选条件后重试 |
| "请先选择需要审批的物料申请单" | 未选中行 | 先勾选 checkbox |
| "请选择数据进行批量编辑" | 未选中行 | 同上 |
| "暂无数据" | 搜索无结果 | 放宽筛选条件 |

---

## 10. DrissionPage 实现参考

```python
# 判断是否选中
def is_checkbox_checked(self, row):
    return self.iframe.run_js(
        f"return window._vtable.getCellCheckboxState(0, {row});"
    )

# 选中行（VTable API）
def set_checkbox(self, row, checked=True):
    self.iframe.run_js(
        f"window._vtable.setCellCheckboxState(0, {row}, {str(checked).lower()});"
    )

# 选中行（PointerEvent 物理模拟）
def click_checkbox_physical(self, row):
    x, y = self.get_cell_viewport_location_relative(0, row)
    self.iframe.actions.move_to((x, y)).click()

# 获取所有选中行的数据
def get_selected_records(self):
    return self.iframe.run_js("""
        const vt = window._vtable;
        return (vt.records || []).filter(r => r._vtable_checkbox);
    """)
```
