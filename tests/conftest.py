"""Shared pytest fixtures.
Layered so unit/api tests can run without spinning up a browser, while
UI tests opt into the full Chromium + tab pipeline via ``ui_tab``. UI
failures additionally archive a screenshot under ``artifacts/``.
"""
from __future__ import annotations
import datetime as _dt
import re
from collections.abc import Iterator
from pathlib import Path
from typing import TYPE_CHECKING, Any
import pytest
from auto_vtable.config import AppSettings, get_settings
from auto_vtable.logging import configure_logging, logger
from auto_vtable.browser import get_browser_for_worker, get_isolated_tab
from auto_vtable.core import tracked_action
if TYPE_CHECKING:
    from DrissionPage.items import ChromiumTab
# Repo root = parent of `tests/`.
_REPO_ROOT = Path(__file__).resolve().parent.parent
_ARTIFACTS_DIR = _REPO_ROOT / "artifacts"
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")
def _get_worker_artifacts_dir(worker_id: str) -> Path:
    """获取当前worker专属的artifacts目录，并行测试时避免文件冲突"""
    worker_dir = _ARTIFACTS_DIR / worker_id
    worker_dir.mkdir(parents=True, exist_ok=True)
    return worker_dir
@pytest.fixture(scope="session", autouse=True)
def _configure_logging() -> None:
    configure_logging()
@pytest.fixture(scope="session")
def app_settings() -> AppSettings:
    return get_settings()
@pytest.fixture(scope="session")
def ui_tab(worker_id: str, app_settings: AppSettings) -> Iterator[ChromiumTab]:
    """Provide a Chromium tab for UI tests.
    支持并行测试，每个worker复用一个浏览器实例，每个测试独占一个独立Tab。
    失败时自动保留截图、操作日志、屏幕录像。
    """
    from auto_vtable.exceptions import BrowserError
    try:
        # 获取当前worker的浏览器实例，session级复用，避免重复启动
        browser = get_browser_for_worker(worker_id, app_settings)
        # 创建独立干净的Tab，自动清除缓存/Cookie，保证测试隔离
        tab = get_isolated_tab(browser)
        # 初始化操作日志列表，开启全链路追踪
        if app_settings.trace_enabled:
            tab._trace_log = []
            # 自动装饰Tab常用操作方法，记录日志并自动重试
            tab.get = tracked_action("导航")(tab.get)
            tab.ele = tracked_action("查找元素")(tab.ele)
            tab.eles = tracked_action("查找元素列表")(tab.eles)
            tab.run_js = tracked_action("运行JS")(tab.run_js)
            tab.refresh = tracked_action("刷新页面")(tab.refresh)
        
        # 启动录像（仅失败用例保留，成功用例自动删除）
        tab._recording_path = None
        if app_settings.record_failures:
            ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
            tab._recording_path = _get_worker_artifacts_dir(worker_id) / f"{ts}_{_safe_filename(tab.tab_id)}.mp4"
            tab.start_recording(save_path=str(tab._recording_path))
        
    except BrowserError as exc:
        pytest.skip(f"Browser unavailable: {exc}")
    
    yield tab
    
    # 测试结束后清理
    if tab._recording_path and tab._recording_path.exists():
        tab.stop_recording()
        # 如果测试没有失败，删除录像文件，仅保留失败用例的录像，节省磁盘空间
        if not getattr(tab, "_test_failed", False):
            tab._recording_path.unlink()
    
    # 关闭当前Tab，浏览器实例继续复用，提升测试速度
    tab.close()
# ---------------------------------------------------------------------------
# Failure archival plumbing
# ---------------------------------------------------------------------------
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo[None]):  # type: ignore[no-untyped-def]
    """Expose call/setup/teardown reports as ``item.rep_<phase>``.
    Allows fixtures to detect failures of the test they wrap.
    """
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)
def _safe_filename(name: str) -> str:
    return _SAFE_NAME.sub("_", name).strip("_") or "test"
def _save_screenshot(tab: Any, item: pytest.Item, worker_id: str) -> Path | None:
    """保存失败时的全页面截图"""
    worker_dir = _get_worker_artifacts_dir(worker_id)
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    target = worker_dir / f"{ts}__{_safe_filename(item.nodeid)}.png"
    try:
        tab.get_screenshot(path=str(target), full_page=True)
    except Exception as exc:  # pragma: no cover - best-effort archival
        logger.warning("Failed to capture UI screenshot: {}", exc)
        return None
    return target
def _save_trace_log(tab: Any, item: pytest.Item, worker_id: str) -> Path | None:
    """保存失败时的操作全链路日志"""
    if not hasattr(tab, "_trace_log") or not isinstance(tab._trace_log, list):
        return None
    worker_dir = _get_worker_artifacts_dir(worker_id)
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    target = worker_dir / f"{ts}__{_safe_filename(item.nodeid)}.log"
    try:
        target.write_text("\n".join(tab._trace_log), encoding="utf-8")
    except Exception as exc:
        logger.warning("Failed to save trace log: {}", exc)
        return None
    return target
@pytest.fixture(autouse=True)
def _ui_failure_archival(request: pytest.FixtureRequest, worker_id: str, app_settings: AppSettings) -> Iterator[None]:
    """测试失败时自动保存截图、操作日志、录像，并嵌入到测试报告中
    仅对使用了ui_tab fixture的UI测试生效，无侵入式。
    """
    yield
    if "ui_tab" not in request.fixturenames:
        return
    rep_call = getattr(request.node, "rep_call", None)
    rep_setup = getattr(request.node, "rep_setup", None)
    failed = (rep_call and rep_call.failed) or (rep_setup and rep_setup.failed)
    if not failed:
        return
    try:
        tab = request.getfixturevalue("ui_tab")
    except Exception:  # fixture本身初始化失败，无需归档
        return
    
    # 标记测试失败，保留录像文件
    tab._test_failed = True
    
    artifacts = []
    # 保存失败截图
    if app_settings.screenshot_on_fail:
        saved_screenshot = _save_screenshot(tab, request.node, worker_id)
        if saved_screenshot:
            artifacts.append(("失败截图", saved_screenshot))
            logger.error("UI测试失败，截图已保存: {}", saved_screenshot)
    # 保存操作追踪日志
    if app_settings.trace_enabled:
        saved_log = _save_trace_log(tab, request.node, worker_id)
        if saved_log:
            artifacts.append(("操作日志", saved_log))
            logger.error("UI测试失败，操作日志已保存: {}", saved_log)
    # 失败录像已自动保留，无需额外处理
    if tab._recording_path and tab._recording_path.exists():
        artifacts.append(("失败录像", tab._recording_path))
        logger.error("UI测试失败，屏幕录像已保存: {}", tab._recording_path)
    
    # 把所有产物嵌入到pytest-html报告中，方便直接查看
    if hasattr(request.node, "extra"):
        for name, path in artifacts:
            if path.suffix.lower() == ".png":
                request.node.extra.append(pytest_html.extras.image(str(path), name=name))
            elif path.suffix.lower() == ".log":
                content = path.read_text(encoding="utf-8")
                request.node.extra.append(pytest_html.extras.text(content, name=name))
            elif path.suffix.lower() in (".mp4", ".webm"):
                request.node.extra.append(pytest_html.extras.html(f'<p><b>{name}:</b> <a href="{path.name}" target="_blank">{path.name}</a></p>'))
# ---------------------------------------------------------------------------
# pytest-html report customization
# ---------------------------------------------------------------------------
def pytest_html_report_title(report):
    report.title = "Auto VTable UI自动化测试报告"
def pytest_html_results_summary(prefix, summary, postfix):
    import sys
    import DrissionPage
    prefix.extend([
        f'<p><b>测试引擎:</b> DrissionPage {DrissionPage.__version__} | Python {sys.version.split()[0]}</p>',
        f'<p><b>运行时间:</b> {_dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>',
        f'<p><b>重试策略:</b> 操作级重试{get_settings().max_retry}次，用例级重试2次</p>',
    ])
