"""VTable + DrissionPage helper.

Encapsulates: instance binding, cell read/locate/click/edit/drag, and a
classification primitive that distinguishes ``link / control / popup /
none`` cells. JavaScript snippets live as sibling ``.js`` files for IDE
support and are loaded once at import time via ``importlib.resources``.
"""

from __future__ import annotations

import json
import time
from importlib.resources import files
from typing import Any, Literal, TypedDict, cast

from DrissionPage.items import ChromiumElement, ChromiumFrame

from auto_vtable.exceptions import (
    VTableBindError,
    VTableCellNotFoundError,
    VTableEditError,
)

# ---------------------------------------------------------------------------
# JS templates (loaded once)
# ---------------------------------------------------------------------------
_JS_DIR = files("auto_vtable.core.js")


def _load(name: str) -> str:
    return (_JS_DIR / name).read_text(encoding="utf-8")


_JS_FAST_BIND = _load("fast_bind.js")
_JS_CLASSIFY = _load("classify_cell.js")
_JS_LOCATE = _load("locate_cell.js")
_JS_IS_VISIBLE = _load("is_visible.js")
_JS_EDIT = _load("edit_cell.js")
_JS_CLICK_AT = _load("click_at.js")


# ---------------------------------------------------------------------------
# Public typed contracts
# ---------------------------------------------------------------------------
class CellInfo(TypedDict):
    """Result of :meth:`FastVTableHelper.classify_cell`."""

    behavior: str
    editable: bool


class _Overview(TypedDict):
    rowCount: int
    colCount: int
    dataCount: int


class _XY(TypedDict):
    x: float
    y: float


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------
class FastVTableHelper:
    """Cohesive set of operations against a single VTable instance.

    Bind the helper to an iframe via :meth:`bind`, then call the other
    methods. The helper holds no state besides the iframe handle and the
    underlying ``.vtable`` element.
    """

    def __init__(self) -> None:
        self.iframe: ChromiumFrame | None = None
        self.vtable_ele: ChromiumElement | None = None

    # ---- 1. Binding -------------------------------------------------------
    def bind(self, iframe: ChromiumFrame) -> None:
        """Attach to ``window._vtable`` inside ``iframe``.

        Raises:
            VTableBindError: when the React fibre traversal cannot find
                the ``vtableInstance`` stateNode.
        """
        self.iframe = iframe
        self.vtable_ele = iframe.ele(".vtable")
        if not bool(iframe.run_js(_JS_FAST_BIND)):
            raise VTableBindError("Failed to attach VTable instance to window._vtable")

    # Backwards-compatible alias used by legacy callers.
    vtable_connection = bind

    def _require_iframe(self) -> ChromiumFrame:
        if self.iframe is None:
            raise VTableBindError("FastVTableHelper not bound; call bind() first")
        return self.iframe

    # ---- 2. Read-only -----------------------------------------------------
    def get_overview(self) -> _Overview:
        iframe = self._require_iframe()
        return cast(
            _Overview,
            iframe.run_js(
                "return {rowCount: window._vtable.rowCount, "
                "colCount: window._vtable.colCount, "
                "dataCount: window._vtable.recordsCount};"
            ),
        )

    def get_all_records(self) -> list[Any]:
        iframe = self._require_iframe()
        return iframe.run_js("return window._vtable.records || [];") or []

    def get_cell_value(self, col: int, row: int) -> Any:
        iframe = self._require_iframe()
        return iframe.run_js(f"return window._vtable.getCellValue({col}, {row});")

    def get_cell_type(self, col: int, row: int) -> str:
        iframe = self._require_iframe()
        return iframe.run_js(f"return window._vtable.getCellType({col}, {row});")

    # ---- 3. Classification ------------------------------------------------
    @staticmethod
    def _is_blue_hex(color: str | None) -> bool:
        """Heuristic: is ``color`` a ``#108ee9``-ish hex string?"""
        if not color:
            return False
        s = color.lstrip("#")
        if len(s) == 3:
            s = "".join(c * 2 for c in s)
        if len(s) != 6 or any(c not in "0123456789abcdefABCDEF" for c in s):
            return False
        r, g, b = int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)
        return b > 150 and b - r > 40 and b - g > 25

    def classify_cell(self, col: int, row: int) -> CellInfo:
        """Decide whether a cell is editable / clickable, and how."""
        iframe = self._require_iframe()
        raw = iframe.run_js(_JS_CLASSIFY, col, row)
        if not raw:
            return {"behavior": "none", "editable": False}
        behavior = raw.get("behavior")
        if isinstance(behavior, dict) and behavior.get("hint") == "popup-candidate":
            fill, cfg, visible = (
                behavior.get("fill"),
                behavior.get("cfg"),
                behavior.get("visible"),
            )
            if fill and self._is_blue_hex(fill) and (fill or "").lower() != (cfg or "").lower():
                behavior = "popup"
            elif fill is None and not visible:
                behavior = "popup-candidate:invisible"
            else:
                behavior = "popup-candidate:no-blue"
        return {"behavior": str(behavior), "editable": bool(raw.get("editable"))}

    def is_editable(self, col: int, row: int) -> bool:
        return self.classify_cell(col, row)["editable"]

    def is_clickable(self, col: int, row: int) -> bool:
        return self.classify_cell(col, row)["behavior"] != "none"

    # ---- 4. Geometry ------------------------------------------------------
    def is_cell_visible(self, col: int, row: int) -> bool:
        iframe = self._require_iframe()
        return bool(iframe.run_js(_JS_IS_VISIBLE, col, row))

    def ensure_cell_visible(self, col: int, row: int) -> None:
        if self.is_cell_visible(col, row):
            return
        iframe = self._require_iframe()
        iframe.run_js(
            "window._vtable.scrollToCell({col: arguments[0], row: arguments[1]});",
            col,
            row,
        )
        time.sleep(0.1)

    def get_cell_viewport_xy(self, col: int, row: int, scroll_to: bool = True) -> tuple[int, int]:
        if scroll_to:
            self.ensure_cell_visible(col, row)
        iframe = self._require_iframe()
        off = cast(_XY | None, iframe.run_js(_JS_LOCATE, col, row))
        if not off or "x" not in off or "y" not in off:
            raise VTableCellNotFoundError(f"Cannot resolve viewport rect for cell ({col}, {row})")
        if self.vtable_ele is None:
            raise VTableBindError("vtable_ele missing; rebind helper")
        cx, cy = self.vtable_ele.rect.viewport_location
        return int(cx + off["x"]), int(cy + off["y"])

    # ---- 5. Click / double-click ------------------------------------------
    _ClickMode = Literal["actions", "js"]

    def click_cell(
        self,
        col: int,
        row: int,
        *,
        double: bool = False,
        mode: _ClickMode = "actions",
    ) -> None:
        iframe = self._require_iframe()
        x, y = self.get_cell_viewport_xy(col, row)
        if mode == "js":
            iframe.run_js(_JS_CLICK_AT, x, y, double)
            return
        actions = iframe.actions.move_to((x, y))
        if double:
            actions.click().wait(0.05).click()
        else:
            actions.click()

    def double_click_cell(self, col: int, row: int) -> None:
        self.click_cell(col, row, double=True)

    # ---- 6. Edit ----------------------------------------------------------
    def edit_cell(self, col: int, row: int, new_value: Any, *, commit: bool = True) -> bool:
        """Update a cell via VTable's internal EditManager.

        Returns ``True`` on success. Raises :class:`VTableEditError` only
        when the editor lifecycle itself fails to start; "no-editor"
        cells return ``False`` so callers can branch politely.
        """
        iframe = self._require_iframe()
        ret = iframe.run_js(_JS_EDIT, col, row, new_value, commit)
        if not ret:
            return False
        if not ret.get("ok"):
            reason = ret.get("reason", "unknown")
            if reason == "no-editor":
                return False
            raise VTableEditError(f"Edit cell ({col}, {row}) failed: {reason}")
        return True

    # ---- 7. Drag select ---------------------------------------------------
    def drag_cells(self, start_col: int, start_row: int, end_col: int, end_row: int) -> None:
        iframe = self._require_iframe()
        self.ensure_cell_visible(start_col, start_row)
        sx, sy = self.get_cell_viewport_xy(start_col, start_row, scroll_to=False)
        iframe.actions.move_to((sx, sy)).hold().wait(0.1)

        self.ensure_cell_visible(end_col, end_row)
        ex, ey = self.get_cell_viewport_xy(end_col, end_row, scroll_to=False)
        iframe.actions.move_to((ex, ey)).wait(0.1).release()

    # ---- 8. Selection -----------------------------------------------------
    def select_cells(self, ranges: list[dict[str, dict[str, int]]]) -> None:
        """``ranges = [{start: {col, row}, end: {col, row}}, ...]``"""
        iframe = self._require_iframe()
        iframe.run_js("window._vtable.selectCells(" + json.dumps(ranges) + ");")

    def get_selected_ranges(self) -> list[dict[str, Any]]:
        iframe = self._require_iframe()
        return iframe.run_js("return window._vtable.getSelectedCellRanges();") or []

    def get_copy_value(self) -> str:
        iframe = self._require_iframe()
        return iframe.run_js("return window._vtable.getCopyValue();") or ""
