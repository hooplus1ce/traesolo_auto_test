"""Application configuration loaded from environment / `.env`.

Centralises every tunable knob so source code stays free of hard-coded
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
