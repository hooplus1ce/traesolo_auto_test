"""Page Object: 销货统计表 (Sales Report)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from auto_vtable.core import FastVTableHelper
from auto_vtable.pages.base import BasePage

if TYPE_CHECKING:
    from DrissionPage.items import ChromiumTab


class SalesReportPage(BasePage):
    """Encapsulates the workflow on the 销货统计表 screen."""

    MENU_NAME = "销货统计表"
    DATE_FILTER_LABEL = "销货时间"

    def __init__(self, tab: ChromiumTab) -> None:
        super().__init__(tab)
        self.vtable = FastVTableHelper()

    # ---- workflow -------------------------------------------------------
    def open(self) -> SalesReportPage:
        self.open_menu(self.MENU_NAME)
        return self

    def search_by_date(self, start: str, end: str) -> SalesReportPage:
        self.expand_filter_panel()
        self.filter_date_range(self.DATE_FILTER_LABEL, start, end)
        self.click_search()
        if not self.wait_table_loaded():
            from auto_vtable.exceptions import BrowserError

            raise BrowserError("Sales report VTable did not finish loading in time")
        return self

    def bind_vtable(self) -> FastVTableHelper:
        """Attach the helper to the visible VTable and return it."""
        self.vtable.bind(self.iframe)
        return self.vtable
