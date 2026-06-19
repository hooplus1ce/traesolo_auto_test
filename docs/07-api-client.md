# 07 · API 客户端

`src/auto_vtable/api/client.py` 是预留的 API 测试骨架。当前**故意保持简单**——
一旦有了实际接口测试场景，按需在这里加重试 / 鉴权 / schema 校验。

## 现状能力

```python
from auto_vtable.api import ApiClient

with ApiClient(timeout=30, cookies={"SESSION": "..."}) as client:
    resp = client.get("/scm-static/foo.json")
    resp = client.post("/api/bar", json={"id": 1})
    raw = client.raw                     # 原生 httpx.Client，逃生口
```

- `base_url` 来自 `settings.base_url`，**测试代码里只写相对路径**。
- 实例本身是 context manager（`__enter__ / __exit__`），离开块自动 `close()`。
- `get / post` 仅是 `httpx.Client` 的薄壳，参数透传。
- `raw` 属性是逃生口——遇到要传 `stream=True` / 自定义 transport 的场景直接
  用底层 client。

## 与登录的协作

API 测试不需要浏览器，只要 cookie：

```python
from auto_vtable.api import ApiClient
from auto_vtable.auth import fetch_login_cookies

cookies = {c["name"]: c["value"] for c in fetch_login_cookies()}
with ApiClient(cookies=cookies) as client:
    ...
```

## 后续扩展建议

1. **鉴权策略类**：把"登录态保活 / token 刷新"封装成 `AuthStrategy` 注入
   `ApiClient`。
2. **重试**：用 `httpx` 的 transport hook 加 5xx / 429 退避。
3. **响应模型**：用 pydantic 模型描述每个接口的响应 schema，统一断言入口。
4. **录制 / 回放**：要做契约测试时引入 `pytest-recording` 或 `vcrpy`。
5. **测试目录**：在 `tests/api/` 下新增（与 `pyproject.toml` 中已声明的
   `api` marker 配套），用 `-m api` 单独跑。

