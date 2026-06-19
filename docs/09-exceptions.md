# 09 · 异常体系

`src/auto_vtable/exceptions.py` 给所有可预期的失败场景配了**类型化异常**，
让测试 / 调用方能用 `pytest.raises(...)` 精确断言，也方便日志聚合时按类
统计。

## 异常树

```
AutoVTableError                        # 包根异常，所有自定义异常的祖先
├── BrowserError                       # Chromium 启不来 / iframe 找不到
├── LoginError                         # 验证码 / 签名 / cookie 流程任一步失败
└── VTableError                        # VTable 相关错误的基类
    ├── VTableBindError                # 找不到 vtableInstance
    ├── VTableCellNotFoundError        # 单元格坐标无法解析
    └── VTableEditError                # 编辑器生命周期失败
```

## 何时抛

| 异常 | 触发位置 | 触发条件（节选） |
|---|---|---|
| `BrowserError` | `browser/factory.py` | `latest_tab` 不可用；找不到可见 tab panel；找不到 iframe |
| `BrowserError` | `pages/base.py` | 当前页面没有搜索按钮 |
| `BrowserError` | `pages/sales_report.py` | `wait_table_loaded()` 超时未结束 loading |
| `LoginError` | `auth/login.py` | 验证码 HTTP ≠ 200；signin 返回非 JSON；signin 没有 Set-Cookie |
| `VTableBindError` | `core/vtable_helper.py` | `fast_bind.js` 返回 false；未 bind 就调方法 |
| `VTableCellNotFoundError` | `core/vtable_helper.py` | `locate_cell.js` 返回 null 或缺 `x/y` 字段 |
| `VTableEditError` | `core/vtable_helper.py` | `editorManager` 启动失败（区别于"无编辑器" → 返回 False） |

## 调用方应当如何处理

- **测试**：直接 `pytest.raises(VTableEditError)` 等，断言精确失败原因。
- **业务代码**：通常向上抛即可；如果你正在写"先试一下，不行就降级"的策略，
  catch 具体子类（如 `VTableEditError`），不要 catch `Exception`。
- **底层"软失败"**：
  - `helper.edit_cell(...)` 在"该单元格本就不可编辑"的情况下**返回 `False`**，
    不抛——给调用方留礼貌跳过的余地；
  - `helper.classify_cell` 即使遍历 scenegraph 失败也会返回降级 behavior，
    永远不会抛。

## 日志策略

- `logging.py` 的默认配置里 `diagnose=False`，**避免在 traceback 里泄露
  `SecretStr`、cookie 等敏感对象**。需要详细栈信息时，临时把
  `configure_logging` 改成 `diagnose=True`，但**不要提交**。
- 所有 logger 都用模块根的 `from auto_vtable.logging import logger`，业务日志
  请走 `logger.info / debug / error`，不要直接 `print`。

