"""基于 loguru 的日志配置模块。

提供统一的日志初始化方法，支持：
- 控制台彩色输出
- 文件日志自动轮转 & 保留策略
- 独立的 ERROR 级别日志文件
"""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger

# ── 默认常量 ────────────────────────────────────────────────────────
LOG_DIR: Path = Path("logs")
LOG_FORMAT: str = (
    "【<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan>】\n"
    "<level>{message}</level>"
)
FILE_FORMAT: str = (
    "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line}\n{message}"
)

_initialized: bool = False
"""模块级标记，避免重复初始化日志系统。"""


def setup_logging(
    level: str = "DEBUG",
    log_dir: Path | str = LOG_DIR,
    rotation: str = "10 MB",
    retention: str = "7 days",
    console: bool = True,
) -> None:
    """初始化日志系统。

    应在应用启动时调用一次。重复调用会被忽略，以防止日志处理器重复注册。

    Parameters
    ----------
    level : str
        最低日志级别，默认 ``"DEBUG"``。
    log_dir : Path | str
        日志文件存放目录，默认 ``logs/``。
    rotation : str
        日志文件轮转策略，默认 ``"10 MB"``。
    retention : str
        日志文件保留策略，默认 ``"7 days"``。
    console : bool
        是否启用控制台输出，默认 ``True``。
    """
    global _initialized  # noqa: PLW0603
    if _initialized:
        return
    _initialized = True

    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    # 移除 loguru 默认的 stderr 处理器
    logger.remove()

    # ── 控制台日志 ──────────────────────────────────────────────
    if console:
        logger.add(
            sys.stderr,
            format=LOG_FORMAT,
            level=level,
            colorize=True,
            backtrace=True,
            diagnose=True,
        )

    # ── 通用文件日志（全量） ─────────────────────────────────────
    logger.add(
        log_dir / "auto_vtable_{time:YYYY-MM-DD}.log",
        format=FILE_FORMAT,
        level=level,
        rotation=rotation,
        retention=retention,
        compression="zip",
        encoding="utf-8",
        enqueue=True,  # 线程安全
        backtrace=True,
        diagnose=True,
    )

    # ── 错误专用日志 ────────────────────────────────────────────
    logger.add(
        log_dir / "error_{time:YYYY-MM-DD}.log",
        format=FILE_FORMAT,
        level="ERROR",
        rotation=rotation,
        retention=retention,
        compression="zip",
        encoding="utf-8",
        enqueue=True,
        backtrace=True,
        diagnose=True,
    )

    logger.info("日志系统初始化完成 | level={} | dir={}", level, log_dir.resolve())
