"""Thin :class:`httpx.Client` wrapper for API tests.

Kept intentionally minimal — extend with auth, retries, schema
validation, etc. as concrete API tests are added.
"""

from __future__ import annotations

from types import TracebackType
from typing import Any, Self

import httpx

from auto_vtable.config import AppSettings, settings
from auto_vtable.logging import logger


class ApiClient:
    """Context-managed HTTP client bound to ``settings.base_url``."""

    def __init__(
        self,
        cfg: AppSettings | None = None,
        *,
        timeout: float = 15.0,
        cookies: dict[str, str] | None = None,
    ) -> None:
        cfg = cfg or settings
        self._client = httpx.Client(
            base_url=cfg.base_url.rstrip("/"),
            timeout=timeout,
            cookies=cookies or {},
        )

    # ---- context manager -------------------------------------------------
    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    # ---- thin pass-throughs ---------------------------------------------
    def get(self, path: str, **kwargs: Any) -> httpx.Response:
        logger.debug("GET {}", path)
        return self._client.get(path, **kwargs)

    def post(self, path: str, **kwargs: Any) -> httpx.Response:
        logger.debug("POST {}", path)
        return self._client.post(path, **kwargs)

    @property
    def raw(self) -> httpx.Client:
        """Escape hatch for advanced usage."""
        return self._client
