"""UI test placeholder.

Mark UI scenarios with ``@pytest.mark.ui`` so CI can opt in/out via
``pytest -m ui`` or ``-m "not ui"``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from DrissionPage.items import ChromiumTab


@pytest.mark.ui
def test_ui_tab_is_alive(ui_tab: ChromiumTab) -> None:
    """Sanity check: the browser fixture yields a usable tab."""
    assert ui_tab is not None
    # Title may be empty before navigation; just make sure the call works.
    _ = ui_tab.title
