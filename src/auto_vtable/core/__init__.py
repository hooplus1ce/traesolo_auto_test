"""Core technical capabilities: VTable helper, JS templates, primitives.
This sub-package contains framework-agnostic technical glue. It must NOT
import from :mod:`auto_vtable.pages` or :mod:`auto_vtable.auth`.
"""
from auto_vtable.core.vtable_helper import CellInfo, FastVTableHelper
from auto_vtable.core.tracer import tracked_action
__all__ = ["CellInfo", "FastVTableHelper", "tracked_action"]
