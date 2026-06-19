"""Core technical capabilities: VTable helper, JS templates, primitives.

This sub-package contains framework-agnostic technical glue. It must NOT
import from :mod:`auto_vtable.pages` or :mod:`auto_vtable.auth`.
"""

from auto_vtable.core.vtable_helper import CellInfo, FastVTableHelper

__all__ = ["CellInfo", "FastVTableHelper"]
