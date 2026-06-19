"""Runnable demo mirroring the original `vtable_tester.main()`.

Usage::

    uv run python examples/demo_vtable.py

Assumes Chromium is already running with the configured ini, and a
VTable-bearing page (e.g. 销货统计表) is open in the latest tab. Edit
the commented block below to drive a fresh login + navigation flow.
"""

from __future__ import annotations

from auto_vtable.browser import get_active_iframe, new_browser_tab
from auto_vtable.core import FastVTableHelper
from auto_vtable.logging import configure_logging, logger


def main() -> None:
    configure_logging()

    tab = new_browser_tab()
    iframe = get_active_iframe(tab)

    # --- Optional: full login + navigation flow --------------------------
    # from auto_vtable.auth import inject_login_cookies
    # from auto_vtable.pages import SalesReportPage
    #
    # inject_login_cookies(tab)
    # page = SalesReportPage(tab).open().search_by_date("2026-06-01", "2026-06-15")
    # vtable = page.bind_vtable()
    # iframe = page.iframe

    helper = FastVTableHelper()
    helper.bind(iframe)
    overview = helper.get_overview()
    logger.info("VTable overview: {}", overview)

    first_data_row = iframe.run_js("return window._vtable.columnHeaderLevelCount;") or 1
    logger.info("Inspecting row {} of every column", first_data_row)
    for col in range(overview["colCount"]):
        header = helper.get_cell_value(col, max(0, first_data_row - 1))
        info = helper.classify_cell(col, first_data_row)
        cell_type = helper.get_cell_type(col, first_data_row)
        logger.info(
            "col={} header={!r} type={} clickable={} editable={} info={}",
            col,
            header,
            cell_type,
            info["behavior"] != "none",
            info["editable"],
            info,
        )

    if helper.is_editable(2, 1):
        ok = helper.edit_cell(2, 1, "123123123123123123123", commit=True)
        logger.info("Edit (2,1): {}", "ok" if ok else "failed")

    helper.drag_cells(1, 1, 16, 3)
    tab.set.window.max()


if __name__ == "__main__":
    main()
