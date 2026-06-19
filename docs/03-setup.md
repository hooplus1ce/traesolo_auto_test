# 03 · 环境与配置

## 先决条件

| 项 | 版本要求 | 说明 |
|---|---|---|
| Python | `>= 3.14` | `pyproject.toml` 强制；`.python-version` 已锁定 |
| uv | 最新稳定版 | 用于依赖同步与脚本执行 |
| Chrome / Chromium | 与 ini 中 `address=127.0.0.1:9229` 匹配 | 见下方 ini 说明 |

## 一次性初始化

```pwsh
# 1. 同步依赖（含 dev）
uv sync --extra dev

# 2. 拷贝配置模板并填写真实值
Copy-Item .env.example .env

# 3. 安装 pre-commit hooks（可选，但建议在本地启用）
uv run pre-commit install
```

> ⚠️ 如果 `ty` 安装失败，可临时降级到 `mypy`：从 `pyproject.toml` 的
> `[project.optional-dependencies].dev` 中移除 `"ty>=..."`。`ty` 是 Astral 的
> alpha 版工具，CLI 还在迭代。

## `.env` 字段

所有变量统一带前缀 `HL_`，由 `pydantic-settings` 自动从 `.env` / 环境变量读取。

| 变量 | 必填 | 默认值 | 说明 |
|---|---|---|---|
| `HL_BASE_URL` | 否 | `https://demo19-scm.hoolinks.com` | SCM 系统根地址 |
| `HL_USERNAME` | **是** | — | 登录用户名 |
| `HL_PASSWORD` | **是** | — | 登录密码（在内存中以 `SecretStr` 持有，repr 不会泄露） |
| `HL_CHROMIUM_INI` | 否 | `./config/dp_configs.ini` | DrissionPage 的 ChromiumOptions ini |
| `HL_LOG_LEVEL` | 否 | `INFO` | `TRACE/DEBUG/INFO/SUCCESS/WARNING/ERROR/CRITICAL` |

加载逻辑：

```python
from auto_vtable.config import settings
settings.base_url           # str
settings.password           # SecretStr，调用 .get_secret_value() 才能拿明文
```

`get_settings()` 用 `lru_cache` 包裹，整个进程一份单例。

## `config/dp_configs.ini` 要点

这是 DrissionPage 的 `ChromiumOptions(ini_path=...)` 直读文件。关键字段：

- `[chromium_options].address = 127.0.0.1:9229` — 远程调试地址；DrissionPage
  会优先 attach 到该端口上已有的浏览器，找不到再启动新的。
- `arguments = [...]` — 关掉首次运行向导、Privacy Sandbox 弹窗、
  Crash 恢复气泡，并指定 `--user-data-dir` 让登录态可以跨会话复用。
- `[timeouts]` — `base=10 / page_load=30 / script=30`。
- `[others]` — 内置 `retry_times=3 / retry_interval=2`。

如果你要换台机器或换 Chrome 安装路径，**只改这个 ini，不要改源码**。

## 常用命令速查

| 操作 | 命令 |
|---|---|
| 安装依赖 | `uv sync --extra dev` |
| 跑全部单元测试 | `uv run pytest tests/unit` |
| 跑 UI 测试 | `uv run pytest tests/ui -m ui` |
| 跑 demo | `uv run python examples/demo_vtable.py` |
| Lint | `uv run ruff check .` |
| Format | `uv run ruff format .` |
| 类型检查 | `uv run ty check` |
| pre-commit 全量 | `uv run pre-commit run --all-files` |

## 第一次跑通（典型路径）

1. `uv sync --extra dev`
2. `Copy-Item .env.example .env` 并填账号
3. 启动 Chrome 监听 9229（DrissionPage 也会自动启动，但本地已开会更稳）
4. `uv run python examples/demo_vtable.py`
5. 看到 loguru 打印 `VTable overview: {...}` 即代表整条链路通了

