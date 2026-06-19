# 05 · 认证与浏览器工厂

## auth/ — 登录链路

SCM 登录是"图形验证码 + form-data"的传统形式，所以这里**不走浏览器，直接用
`httpx` 拉验证码图片，再用 `ddddocr` 离线识别**，效率比 UI 模拟高一个数量级。

### `fetch_login_cookies(cfg)`

流程：

```text
UUID 生成 SESSION cookie
   │
   ▼
GET  {base}/validateCode.json?key=regValidateCode    (带 SESSION + 浏览器拟态 headers)
   │
   ▼
ddddocr.classification(image_bytes)   →  numeric code
   │
   ▼
POST {base}/signin.html  data={username, userpwd, vcode}
   │
   ▼
httpx.Response.cookies   →  [{name, value}, ...]
```

- `ddddocr.set_ranges("0123456789")` 限定字符集，准确率 ≈ 100%；
- 没拿到 cookie 或返回非 JSON 一律抛 `LoginError`；
- 整段不打明文密码（`SecretStr.get_secret_value()` 只在 POST data 时调用）。

### `inject_login_cookies(tab, cfg)`

```python
tab.get(f"{base}/scm-static/scm-admin/scm-admin/#/")  # 先建立 same-origin context
tab.set.cookies(cookies)
tab.refresh()
```

**为什么必须先 `tab.get(...)` 再 `set.cookies`**：DrissionPage 在 about:blank
空白页直接写 cookie 时会因为 path / origin 不匹配被丢弃，必须先访问目标域。
踩过这个坑就不用再踩第二次。

### 异常

| 触发 | 异常 |
|---|---|
| 验证码 HTTP ≠ 200 | `LoginError("Captcha request failed: HTTP ...")` |
| `signin.html` 返回非 JSON | `LoginError("Signin returned non-JSON body: ...")` |
| HTTP 200 但没有 Set-Cookie | `LoginError("Signin succeeded HTTP-wise but issued no cookies: ...")` |

## browser/ — Chromium 工厂

### `new_browser_tab(cfg)`

```python
co = ChromiumOptions(ini_path=cfg.chromium_ini)
browser = Chromium(addr_or_opts=co)
tab = browser.latest_tab
if tab is None or isinstance(tab, str):
    raise BrowserError(...)
return tab
```

要点：

- ini 路径来自 `settings.chromium_ini`，**源码不直接构造 `ChromiumOptions`
  字段**——所有差异（profile 路径、调试端口、headless 等）都改 ini。
- DrissionPage 的类型 stub 标注 `latest_tab` 可能返回 `str`（脱机 tab id），
  这里显式拒绝。
- 这函数只负责返回 **ChromiumTab**，不负责打开任何 URL；URL 在 page 层处理。

### `get_active_iframe(tab, *, timeout=5.0)`

SCM 每个菜单页都跑在 Ant Design `Tabs` 组件下的 iframe 里。这个函数：

1. 等待 `div[role=tabpanel][aria-hidden=false]` 出现；
2. 在该 panel 内取第一个 `iframe`；
3. 任何一步超时都抛 `BrowserError`。

这是 page 层进入"业务上下文"的入口，所以 `BasePage.iframe` 属性懒加载就用它。

## 登录 + 浏览器的协作模式

```python
from auto_vtable.browser import new_browser_tab
from auto_vtable.auth import inject_login_cookies

tab = new_browser_tab()
inject_login_cookies(tab)        # cookie 注入完成，已在 SCM 主页
# 之后所有 page object 都基于这个 tab 工作
```

如果你只想跑接口测试，**直接用 `auth.fetch_login_cookies()` 拿到 cookie，喂给
`api.ApiClient(cookies=...)` 即可，完全不需要启动浏览器**。

