# 01 · 项目概览

## 业务背景

Hoolinks SCM 是一个基于 React + Ant Design 的 Web 系统，**核心数据网格使用
VisActor 出品的 VTable，渲染在 Canvas 上**——这意味着传统 DOM 选择器 / 标准
Selenium 操作几乎无效，需要直接走 VTable 暴露的 JS 实例 API（坐标、编辑器、
滚动）来驱动它。

`auto-vtable` 这个仓库就是把"驱动 VTable + SCM 这一类页面"的所有底层能力沉淀
成一个 Python 包，让上层只写**Page Object** 和**测试用例**。

## 范围

| 已覆盖 | 暂未覆盖 |
|---|---|
| Chromium 启动 / iframe 解析 | Playwright 实现 |
| SCM 验证码 + 登录 cookie 注入 | 多账号 / 多租户 |
| VTable 绑定、读取、可点击 / 可编辑分类 | 复制 / 粘贴 与剪贴板交互 |
| 单元格点击、双击、编辑、拖选、范围选 | 富文本 / 图片单元格 |
| 销货统计表 (`SalesReportPage`) 端到端流程 | 其它 SCM 模块 |
| 失败截图自动归档 | Allure / 富报告 |
| pytest marker 区分 unit / ui / api / e2e | CI 配置文件 |

## 顶层入口

```
examples/demo_vtable.py        # 等价于历史脚本 vtable_tester.main()
tests/unit                     # 不依赖浏览器的纯逻辑测试
tests/ui                       # @pytest.mark.ui，依赖 Chromium
```

## 与 `legacy/` 的关系

`legacy/` 目录是历史探索脚本（`vtable_tester.py`、`fast_vtable_helper.py`、
`set_LoginAuth.py`、`testVtable.py`、`test_ui*.py` 及其 markdown / json /
png / xlsx 副产物）的本地停放区：

- 已在 `.gitignore` 中排除，**不会进版本库**；
- 不参与 `ruff` / `ty` / `pytest`；
- 仅作业务知识考古之用；
- **新逻辑一律写到 `src/auto_vtable/` 下**，遇到价值代码再迁过来。

