"""Loguru configuration entrypoint.

Call :func:`configure_logging` once at process start (e.g. in test
``conftest.py`` or in an example's ``__main__``). Library code itself
never touches sinks, so importing the package has no side effects.
"""

from __future__ import annotations

import sys

from loguru import logger

from auto_vtable.config import settings

_DEFAULT_FORMAT = (
    "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
    "<level>{message}</level>"
)

_configured = False


def configure_logging(level: str | None = None) -> None:
    """Install the project's standard loguru sink.

    Idempotent: subsequent calls are no-ops so that pytest collection +
    individual scripts can both invoke it safely.
    """
    global _configured
    if _configured:
        return

    logger.remove()
    logger.add(
        sys.stderr,
        level=level or settings.log_level,
        format=_DEFAULT_FORMAT,
        backtrace=True,
        diagnose=False,  # avoid leaking secrets in tracebacks
        enqueue=False,
    )
    _configured = True


__all__ = ["configure_logging", "logger"]
