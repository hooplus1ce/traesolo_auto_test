"""Loguru configuration entrypoint.

Single source of truth for logging across the project. Call
:func:`configure_logging` once at process start (e.g. in test
``conftest.py`` or in an example's ``__main__``). Library code itself
never touches sinks, so importing the package has no side effects.

Sinks installed (unless disabled via kwargs):
  * stderr — colored, single-line, with level icon
  * rotating file — all levels, 10 MB per file, 7 days retained, zipped
  * error file — ERROR only, same rotation policy
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import TYPE_CHECKING

from loguru import logger

from auto_vtable.config import AppSettings, settings

if TYPE_CHECKING:
    from loguru import Message as _LoguruMessage
    from loguru import Record as _LogRecord

# ---------------------------------------------------------------------------
# Rich console for colored terminal output
# ---------------------------------------------------------------------------
# rich handles Windows ANSI/VT processing internally, with automatic
# fallback to the legacy Win32 Console API when VT is unavailable.
from rich.console import Console
from rich.text import Text
from rich.traceback import Traceback

_console: Console | None = None

# ---------------------------------------------------------------------------
# Format strings
# ---------------------------------------------------------------------------
# Single-line terminal format. Trade-offs vs. the old two-line layout:
#   + same log line fits on one screen row, easier to scan vertically
#   + path shortened (core.vtable_helper:88 instead of
#     auto_vtable.core.vtable_helper:get_overview:88)
#   + level icon prefix so severity is visible even without color
# ASCII only — no full-width brackets that break alignment on dubious fonts.
_CONSOLE_FORMAT = (
    "<green>{time:HH:mm:ss.SSS}</green> "
    "<level>{extra[icon]:>2}</level> "
    "<level>{level:<7}</level> "
    "<cyan>{extra[mod]}</cyan>:<cyan>{line:>3}</cyan> "
    "<level>{message}</level>"
)

# No colors / no icons in files — grep friendly and CI/CD safe.
_FILE_FORMAT = "{time:YYYY-MM-DD HH:mm:ss.SSS} {level:<7} {extra[mod]}:{line:>3} {message}"

# Modules whose INFO/DEBUG chatter is usually noise. Their noisy levels
# are suppressed; warnings & errors still come through. Add more here.
_NOISY_MODULES = (
    "urllib3",
    "httpx",
    "httpcore",
    "DrissionPage",
    "websocket",
    "asyncio",
)


# ---------------------------------------------------------------------------
# Level icons
# ---------------------------------------------------------------------------
_LEVEL_ICONS: dict[str, str] = {
    "TRACE": "🔍",
    "DEBUG": "🐛",
    "INFO": "💡",
    "SUCCESS": "✅",
    "WARNING": "⚠️",
    "ERROR": "❌",
    "CRITICAL": "🚨",
}

# Rich text styles per level — used by the console sink.
_LEVEL_STYLES: dict[str, str] = {
    "TRACE": "dim",
    "DEBUG": "blue",
    "INFO": "green",
    "SUCCESS": "bold green",
    "WARNING": "yellow",
    "ERROR": "red",
    "CRITICAL": "bold red",
}


# ---------------------------------------------------------------------------
# Patcher + filter
# ---------------------------------------------------------------------------
def _patcher(record: _LogRecord) -> None:
    """Shorten module path and inject a level icon into every record.

    When a stdlib log was routed via :class:`_InterceptHandler`, the
    true originating logger name is stashed in ``extra["_orig_name"]``;
    we restore it onto ``record["name"]`` so the noisy-module filter
    and module-shortening both behave as expected.
    """
    extra = record["extra"]
    orig = extra.get("_orig_name")
    if orig:
        record["name"] = orig
        extra.pop("_orig_name", None)

    name = record["name"] or ""
    if name.startswith("auto_vtable."):
        record["extra"]["mod"] = name.removeprefix("auto_vtable.")
    elif name.startswith("__main__"):
        record["extra"]["mod"] = "app"
    else:
        record["extra"]["mod"] = name
    record["extra"]["icon"] = _LEVEL_ICONS.get(record["level"].name, "·")


def _not_noisy(record: _LogRecord) -> bool:
    """Filter out INFO/DEBUG from third-party libraries."""
    if record["level"].no < logger.level("WARNING").no:
        mod = record["name"] or ""
        if any(mod == noisy or mod.startswith(noisy + ".") for noisy in _NOISY_MODULES):
            return False
    return True


class _InterceptHandler(logging.Handler):
    """Bridge stdlib ``logging`` records into loguru.

    Third-party libraries (httpx, DrissionPage, urllib3, ...) emit via
    Python's stdlib ``logging``. Without this handler their logs bypass
    loguru entirely, so the noise filter above never gets a chance to
    run. We install this handler on the root stdlib logger and let
    loguru accept the records, stashing the original logger name in
    ``extra`` so :func:`_patcher` and :func:`_not_noisy` see it.
    """

    def emit(self, record: logging.LogRecord) -> None:
        # Map stdlib level numbers to loguru level names.
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno
        logger.bind(_orig_name=record.name).opt(
            exception=record.exc_info,
            ansi=False,
        ).log(level, record.getMessage())


def _install_stdlib_intercept() -> None:
    """Replace the root stdlib logger's handlers with :class:`_InterceptHandler`."""
    root = logging.getLogger()
    root.handlers = [_InterceptHandler()]
    root.setLevel(logging.DEBUG)


# ---------------------------------------------------------------------------
# Rich console sink
# ---------------------------------------------------------------------------
def _get_console() -> Console:
    """Lazily create a :class:`rich.Console` bound to stderr.

    ``force_terminal=True`` ensures color codes are emitted even when
    the stream is piped (e.g. inside ``uv run`` or VS Code tasks).
    """
    global _console
    if _console is None:
        _console = Console(stderr=True, force_terminal=True)
    return _console


def _rich_sink(message: _LoguruMessage) -> None:
    """Loguru sink that renders colored output via :class:`rich.Console`.

    Replaces loguru's built-in ``colorize=True`` ANSI path with rich's
    terminal engine, which has superior Windows support (automatic VT
    detection, Win32 Console API fallback, truecolor support).
    """
    record = message.record
    level_name = record["level"].name
    style = _LEVEL_STYLES.get(level_name, "")

    time_str = record["time"].strftime("%H:%M:%S.%f")[:-3]
    icon = record["extra"].get("icon", "·")
    mod = record["extra"].get("mod", "")
    line_no = record["line"]
    msg_text = record["message"]

    text = Text()
    text.append(time_str, style="green")
    text.append(" ")
    text.append(f"{icon:>2}", style=style)
    text.append(" ")
    text.append(f"{level_name:<7}", style=style)
    text.append(" ")
    text.append(f"{mod}:{line_no:>3}", style="cyan")
    text.append(" ")
    text.append(msg_text, style=style)

    console = _get_console()
    console.print(text)

    if record["exception"]:
        exc_type, exc_value, exc_tb = record["exception"]
        console.print(
            Traceback.from_exception(
                exc_type or type(exc_value) if exc_value else BaseException,
                exc_value or BaseException(),
                exc_tb,
                show_locals=False,
                word_wrap=True,
            )
        )


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def configure_logging(
    level: str | None = None,
    *,
    cfg: AppSettings | None = None,
    log_dir: Path | None = None,
    rotation: str = "10 MB",
    retention: str = "7 days",
    console: bool = True,
    file: bool = True,
    error_file: bool = True,
) -> None:
    """Install the project's loguru sinks.

    Replaces existing handlers instead of stacking them, so re-invoking
    (e.g. pytest session + a per-module setup) stays safe without a
    module-level ``_initialized`` flag.

    Parameters
    ----------
    level:
        Minimum level for the console + main file sinks. Defaults to
        ``cfg.log_level``.
    cfg:
        Settings override; defaults to :data:`auto_vtable.config.settings`.
    log_dir:
        Directory for rotating files. Defaults to ``cfg.log_dir``.
    rotation, retention:
        Loguru file-rotation strings; defaults are 10 MB / 7 days.
    console, file, error_file:
        Toggle individual sinks (e.g. ``configure_logging(file=False)``
        for a quick local run that only needs console output).
    """
    cfg = cfg or settings
    effective_level = level or cfg.log_level
    log_dir_path = Path(log_dir) if log_dir else cfg.log_dir

    # Replace ALL handlers each call — guarantees a clean slate even when
    # the function is re-entered (no global flag, no stale handlers).
    logger.remove()
    logger.configure(patcher=_patcher)

    if console:
        logger.add(
            _rich_sink,
            format="{message}",  # all formatting is done in the sink
            level=effective_level,
            backtrace=False,
            diagnose=False,  # never print secrets in terminal tracebacks
            filter=_not_noisy,
            enqueue=False,  # direct stderr; tests want synchronous output
        )

    if file:
        log_dir_path.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_dir_path / "auto_vtable_{time:YYYY-MM-DD}.log",
            format=_FILE_FORMAT,
            level=effective_level,
            rotation=rotation,
            retention=retention,
            compression="zip",
            encoding="utf-8",
            enqueue=True,  # thread-safe; safe under pytest-xdist
            backtrace=True,
            diagnose=False,
            filter=_not_noisy,
        )

    if error_file:
        log_dir_path.mkdir(parents=True, exist_ok=True)
        logger.add(
            log_dir_path / "error_{time:YYYY-MM-DD}.log",
            format=_FILE_FORMAT,
            level="ERROR",
            rotation=rotation,
            retention=retention,
            compression="zip",
            encoding="utf-8",
            enqueue=True,
            backtrace=True,
            diagnose=False,  # keep credentials out of the error file too
        )

    # Route third-party stdlib logging into loguru so the noise filter
    # applies uniformly and there is a single rendering pipeline.
    _install_stdlib_intercept()

    logger.debug(
        "logging configured | level={} | dir={} | sinks=console={},file={},error_file={}",
        effective_level,
        log_dir_path,
        console,
        file,
        error_file,
    )


__all__ = ["configure_logging", "logger"]
