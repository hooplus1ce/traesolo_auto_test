"""Typed exception hierarchy for the automation platform.

Use specific exceptions over plain :class:`RuntimeError` so callers and
tests can branch on failure modes deterministically.
"""

from __future__ import annotations


class AutoVTableError(Exception):
    """Base class for every error raised by this package."""


# --- Browser / session ------------------------------------------------------


class BrowserError(AutoVTableError):
    """Raised when the Chromium driver cannot start or attach."""


class LoginError(AutoVTableError):
    """Login flow (credentials, captcha, cookie) failed."""


# --- VTable -----------------------------------------------------------------


class VTableError(AutoVTableError):
    """Base class for VTable-specific failures."""


class VTableBindError(VTableError):
    """Failed to locate / attach the VTable instance to ``window._vtable``."""


class VTableCellNotFoundError(VTableError):
    """A cell coordinate cannot be resolved on the current grid."""


class VTableEditError(VTableError):
    """Editor lifecycle (start/setValue/commit) failed."""
