"""Browser bootstrapping (Chromium tab + active iframe)."""
from auto_vtable.browser.factory import (
    get_active_iframe,
    new_browser_tab,
    get_browser_for_worker,
    get_isolated_tab,
)
__all__ = ["get_active_iframe", "new_browser_tab", "get_browser_for_worker", "get_isolated_tab"]
