"""Application configuration loaded from environment / `.env`.
Centralizes every tunable knob so source code stays free of hard-coded
URLs, credentials and paths. Backed by pydantic-settings v2.
Usage::
    from auto_vtable.config import settings
    print(settings.base_url)
"""
from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from typing import Literal
from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
LogLevel = Literal["TRACE", "DEBUG", "INFO", "SUCCESS", "WARNING", "ERROR", "CRITICAL"]
class AppSettings(BaseSettings):
    """Runtime settings for the automation platform.
    Reads from environment variables (prefix ``HL_``) and ``.env`` at the
    project root. Missing required values raise at startup, which is the
    behaviour we want for a CI/CD scenario.
    """
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="HL_",
        extra="ignore",
        case_sensitive=False,
    )
    # --- Target system ----------------------------------------------------
    base_url: str = Field(
        default="https://demo19-scm.hoolinks.com",
        description="Root URL of the system under test.",
    )
    # --- Login ------------------------------------------------------------
    username: str = Field(..., description="SCM login username.")
    password: SecretStr = Field(..., description="SCM login password.")
    # --- Browser ----------------------------------------------------------
    chromium_ini: Path = Field(
        default=Path("./config/dp_configs.ini"),
        description="DrissionPage ChromiumOptions ini file.",
    )
    headless: bool = Field(
        default=False,
        description="是否以无头模式运行浏览器，CI环境建议开启",
    )
    default_timeout: float = Field(
        default=10.0,
        description="全局默认超时时间（秒）",
    )
    # --- Testing ----------------------------------------------------------
    screenshot_on_fail: bool = Field(
        default=True,
        description="测试失败时是否自动截图并嵌入报告",
    )
    record_failures: bool = Field(
        default=False,
        description="测试失败时是否保留屏幕录像，仅失败用例保留",
    )
    trace_enabled: bool = Field(
        default=True,
        description="是否启用操作全链路追踪，失败时导出操作日志",
    )
    artifacts_dir: Path = Field(
        default=Path("./artifacts"),
        description="测试产物存储目录（截图/录像/日志/报告）",
    )
    max_retry: int = Field(
        default=2,
        description="操作/用例最大重试次数",
    )
    # --- Logging ----------------------------------------------------------
    log_level: LogLevel = Field(default="INFO")
    log_dir: Path = Field(
        default=Path("./logs"),
        description="Directory for rotating log files (utf-8, zip-rotated).",
    )
@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return a process-wide singleton of :class:`AppSettings`."""
    return AppSettings()  # type: ignore[call-arg]
# Convenience alias for top-level imports.
settings: AppSettings = get_settings()
