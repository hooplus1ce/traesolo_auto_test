"""Common base for Ant Design + iframe-based SCM pages.

Subclasses inherit menu navigation, search/filter helpers and table
loading-state checks. Page-specific logic stays in the subclass.
"""

from __future__ import annotations

import time
from typing import TYPE_CHECKING, cast

from auto_vtable.browser import get_active_iframe
from auto_vtable.exceptions import BrowserError
from auto_vtable.logging import logger

if TYPE_CHECKING:
    from DrissionPage._elements.chromium_element import ChromiumElement
    from DrissionPage.items import ChromiumFrame, ChromiumTab


class BasePage:
    """Base Page Object. Holds the tab and lazily resolves the iframe."""

    def __init__(self, tab: ChromiumTab) -> None:
        self.tab = tab
        self._iframe: ChromiumFrame | None = None

    # ---- iframe lifecycle ------------------------------------------------
    @property
    def iframe(self) -> ChromiumFrame:
        if self._iframe is None:
            self._iframe = get_active_iframe(self.tab)
        return self._iframe

    def refresh_iframe(self) -> ChromiumFrame:
        self._iframe = get_active_iframe(self.tab)
        return self._iframe

    # ---- menu navigation -------------------------------------------------
    def open_menu(self, menu_name: str) -> None:
        """Switch to ``menu_name``. Closes a stale tab of the same name first."""
        tab = self.tab
        tab.wait.doc_loaded(timeout=30, raise_err=False)
        tab.set.show_trail()
        try:
            existing_selector = f"t:span@@class=ant-dropdown-trigger@@text()={menu_name}"
            if tab.wait.ele_displayed(existing_selector, timeout=2, raise_err=False):
                close_btn = cast(
                    "ChromiumElement",
                    tab.ele(existing_selector).next(".$anticon-close", index=1),
                )
                tab.actions.move_to(close_btn, duration=0).wait(0.2).click(times=2)

            menu_pos = cast(
                "ChromiumElement",
                tab.ele("t:div@@class=ant-layout-header").ele(
                    "t:div@@class=ant-select-selection__rendered"
                ),
            )
            (
                tab.actions.move_to(menu_pos.east(index=1), duration=0)
                .click()
                .wait(0.2)
                .click(menu_pos)
                .type(menu_name, 0.2)
                .click(f"t:li@@text()={menu_name}")
            )
        finally:
            tab.set.show_trail(False)
        logger.info("Opened menu: {}", menu_name)
        # Force iframe re-resolution after navigation.
        self._iframe = None

    # ---- toolbar actions -------------------------------------------------
    def expand_filter_panel(self) -> None:
        """Switch to inline filter mode, then expand & reset."""
        iframe = self.iframe
        if not iframe.wait.eles_loaded(
            "t:i@@class=anticon anticon-bars", timeout=3, raise_err=False
        ):
            return
        bars = iframe.ele("t:i@@class=anticon anticon-bars").parent("t:button", index=1)

        for _ in range(5):
            (
                iframe.actions.move_to(bars, duration=0.3)
                .click()
                .wait(0.2)
                .move_to("t:li@@text()=内联模式", duration=0.3)
                .click()
            )
            time.sleep(0.2)
            li = iframe.ele("t:li@@text()=内联模式", timeout=1)
            if li and "selected" in (li.attr("class") or ""):
                break

        if iframe.wait.eles_loaded("t:button@@tx():展开", timeout=0.5, raise_err=False):
            iframe.ele("t:button@@tx():展开", timeout=1).wait(0.2).click()
        iframe.ele("t:button@@tx():重置", timeout=3).wait(0.2).click()

    def click_search(self) -> None:
        iframe = self.iframe
        if not iframe.wait.eles_loaded(
            "t:i@@class=anticon anticon-search", timeout=3, raise_err=False
        ):
            raise BrowserError("Search button not found on current page")
        btn = iframe.ele('xpath://i[contains(@class,"anticon-search")]')
        iframe.actions.move_to(btn, duration=0).click()

    def filter_date_range(self, label: str, start: str, end: str) -> None:
        """Fill a date-range filter identified by its visible label."""
        iframe = self.iframe
        row_selector = f"t:div@@class=ant-col-8@@tx():{label}"
        if not iframe.wait.ele_displayed(row_selector, timeout=3, raise_err=False):
            logger.warning("Date filter row not found: {}", label)
            return
        date_input = iframe.ele(row_selector).next(index=2)
        iframe.actions.move_to(date_input, duration=0).wait(0.1).click()

        if not iframe.wait.eles_loaded(
            "t:div@@class=ant-calendar-panel", timeout=3, raise_err=False
        ):
            logger.warning("Calendar panel did not open for: {}", label)
            return

        panel = iframe.ele("t:div@@class=ant-calendar-panel")
        (
            panel.ele("t:input@@placeholder=结束日期", timeout=20)
            .click()
            .wait(0.2)
            .input(end, clear=True)
            .wait(0.2)
        )
        (
            panel.ele("t:input@@placeholder=开始日期", timeout=20)
            .click()
            .wait(0.2)
            .input(start, clear=True)
            .wait(0.2)
        )

    # ---- table loading state --------------------------------------------
    def wait_table_loaded(self, *, timeout: float = 20.0) -> bool:
        """Return ``True`` when the VTable spinner finishes within ``timeout``."""
        iframe = self.iframe
        loading_xpath = (
            "xpath://div[@class='page-content']//div[contains(@class, 'vtable-loading')]"
        )
        iframe.wait.eles_loaded(loading_xpath, timeout=3, raise_err=False)
        return bool(iframe.wait.ele_deleted(loading_xpath, timeout=timeout, raise_err=False))
