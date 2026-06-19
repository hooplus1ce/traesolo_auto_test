"""Chromium / Tab / iframe construction.

Thin factories around DrissionPage so the rest of the code never deals
with config-file paths or driver instantiation directly.
"""

from __future__ import annotations

from DrissionPage import Chromium, ChromiumOptions
from DrissionPage.items import ChromiumFrame, ChromiumTab

from auto_vtable.config import AppSettings, settings
from auto_vtable.exceptions import BrowserError
from auto_vtable.logging import logger


def new_browser_tab(cfg: AppSettings | None = None) -> ChromiumTab:
    """Start (or attach to) Chromium and return its latest tab."""
    cfg = cfg or settings
    ini_path = str(cfg.chromium_ini)
    logger.info("Starting Chromium with ini={}", ini_path)
    co = ChromiumOptions(ini_path=ini_path)
    browser = Chromium(addr_or_opts=co)
    tab = browser.latest_tab
    # DrissionPage's stubs allow `latest_tab` to return a tab id (str) when
    # the tab handle is detached. Reject that path explicitly.
    if tab is None or isinstance(tab, str):
        raise BrowserError("Chromium started but no active ChromiumTab was returned")
    return tab


def get_active_iframe(tab: ChromiumTab, *, timeout: float = 5.0) -> ChromiumFrame:
    """Return the iframe of the visible Ant Design tab panel.

    Raises:
        BrowserError: when no visible tab panel / iframe is loaded in time.
    """
    if not tab.wait.eles_loaded(
        "t:div@@role=tabpanel@@aria-hidden=false", timeout=timeout, raise_err=False
    ):
        raise BrowserError("No visible tab panel within timeout")

    panel = tab.ele("t:div@@role=tabpanel@@aria-hidden=false", timeout=3)
    iframe = panel.get_frame("t:iframe", timeout=3)
    if iframe is None:
        raise BrowserError("Active tab panel has no iframe")
    logger.debug("Active iframe acquired")
    return iframe
