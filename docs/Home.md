# Auto VTable Wiki

> Hoolinks SCM 系统的 UI / API 自动化测试平台。基于 **DrissionPage** 操控 Chromium，
> 用 **httpx** 做接口侧扩展，核心难点是稳定地驱动 SCM 中基于 Canvas 的 **VTable** 组件。

## 文档导航

- [01 - 项目概览](./01-overview.md)
- [02 - 架构与目录结构](./02-architecture.md)
- [03 - 环境与配置](./03-setup.md)
- [04 - 核心模块：FastVTableHelper](./04-core-vtable-helper.md)
- [05 - 认证与浏览器工厂](./05-auth-and-browser.md)
- [06 - Page Object 体系](./06-page-objects.md)
- [07 - API 客户端](./07-api-client.md)
- [08 - 测试与 CI 约定](./08-testing.md)
- [09 - 异常体系](./09-exceptions.md)
- [10 - 开发规范与路线图](./10-conventions-and-roadmap.md)

### 附录

- [A1 - JS 模板速查](./A1-js-reference.md)
- [A2 - 术语表](./A2-glossary.md)
- [A3 - 故障排查手册](./A3-troubleshooting.md)

## 一句话定位

把"登录 → 进菜单 → 过滤 → 操作 VTable 单元格"这条业务链路的所有副作用拆开，
在每一层都给出**类型化契约 + 可测试的最小单元**，让后续业务测试只关心
"打开哪个页面、做什么动作、验什么结果"。

## 关键技术决策一览

| 决策 | 现状 | 备注 |
|---|---|---|
| 包管理 | `uv` + `pyproject.toml` | 锁文件 `uv.lock` 入库 |
| Python | `>=3.14` | `target-version = "py314"` |
| UI 驱动 | `DrissionPage 4.2.0b17` | 已在路线图中预留 Playwright 迁移 |
| 验证码 | `ddddocr-unofficial` | 仅识别数字字符集 |
| 配置 | `pydantic-settings v2` + `.env` | 前缀 `HL_`，源码零硬编码 |
| 日志 | `loguru` | 在测试 / 脚本入口显式 `configure_logging()` |
| Lint/Format | `ruff` | 替代 black/isort/flake8 |
| 类型检查 | `ty` (Astral, alpha) | 不可用时可临时换 mypy |
| 测试 | `pytest 8` + 自定义 marker | `ui` / `api` / `e2e` |

## 谁该读哪一节

- **新人入职 / 第一次跑通**：读 [03 - 环境与配置](./03-setup.md)。
- **写新页面的业务测试**：读 [06 - Page Object 体系](./06-page-objects.md) 和
  [04 - 核心模块：FastVTableHelper](./04-core-vtable-helper.md)。
- **调试 VTable 异常 / 自定义渲染单元格**：读 [04 - 核心模块：FastVTableHelper](./04-core-vtable-helper.md)
  与 [09 - 异常体系](./09-exceptions.md)。
- **接管 CI / 发布流程**：读 [08 - 测试与 CI 约定](./08-testing.md)。
