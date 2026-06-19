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

if TYPE_CHECKING:
    from DrissionPage.items import ChromiumTab


# Repo root = parent of `tests/`.
_ARTIFACTS_DIR = Path(__file__).resolve().parent.parent / "artifacts"
_SAFE_NAME = re.compile(r"[^A-Za-z0-9._-]+")


@pytest.fixture(scope="session", autouse=True)
def _configure_logging() -> None:
    configure_logging()


@pytest.fixture(scope="session")
def app_settings() -> AppSettings:
    return get_settings()


@pytest.fixture(scope="session")
def ui_tab() -> Iterator[ChromiumTab]:
    """Provide a Chromium tab for UI tests.

    Skips automatically when the browser cannot be started — typical on
    a headless CI runner that doesn't have Chromium configured.
    """
    from auto_vtable.browser import new_browser_tab
    from auto_vtable.exceptions import BrowserError

    try:
        tab = new_browser_tab()
    except BrowserError as exc:
        pytest.skip(f"Browser unavailable: {exc}")
    yield tab
    # Intentionally do not close: in the local workflow you want to keep
    # the browser open between runs. CI should set its own teardown.


# ---------------------------------------------------------------------------
# Failure-screenshot plumbing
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


def _save_screenshot(tab: Any, item: pytest.Item) -> Path | None:
    _ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    ts = _dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    target = _ARTIFACTS_DIR / f"{ts}__{_safe_filename(item.nodeid)}.png"
    try:
        # DrissionPage exposes get_screenshot(path=...) returning the saved path.
        tab.get_screenshot(path=str(target), full_page=True)
    except Exception as exc:  # pragma: no cover - best-effort archival
        logger.warning("Failed to capture UI screenshot: {}", exc)
        return None
    return target


@pytest.fixture(autouse=True)
def _ui_failure_screenshot(request: pytest.FixtureRequest) -> Iterator[None]:
    """Save a screenshot to ``artifacts/`` whenever a UI test fails.

    Activates only for tests that already use the ``ui_tab`` fixture, so
    unit/api tests pay zero cost.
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
    except Exception:  # fixture itself blew up; nothing to screenshot
        return
    saved = _save_screenshot(tab, request.node)
    if saved is not None:
        logger.error("UI test failed; screenshot saved to {}", saved)
