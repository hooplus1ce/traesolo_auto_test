"""Browser bootstrapping (Chromium tab + active iframe)."""

from auto_vtable.browser.factory import (
    get_active_iframe,
    new_browser_tab,
)

__all__ = ["get_active_iframe", "new_browser_tab"]
