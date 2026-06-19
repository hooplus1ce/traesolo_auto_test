"""Smoke tests that don't need a browser.

These verify that the package skeleton imports, config loads from
``.env``, and pure helpers behave. Run with ``pytest tests/unit``.
"""

from __future__ import annotations

import pytest

from auto_vtable.config import AppSettings
from auto_vtable.core import FastVTableHelper
from auto_vtable.exceptions import VTableBindError


def test_settings_loads_from_env(app_settings: AppSettings) -> None:
    assert app_settings.base_url.startswith("http")
    assert app_settings.username, "HL_USERNAME must be set in .env"
    # SecretStr never logs the underlying value — make sure it stays opaque.
    assert "SecretStr" in repr(type(app_settings.password))


def test_helper_requires_bind_before_use() -> None:
    helper = FastVTableHelper()
    with pytest.raises(VTableBindError):
        helper.get_overview()


@pytest.mark.parametrize(
    ("color", "expected"),
    [
        ("#108ee9", True),
        ("#1890ff", True),
        ("#ff4d4f", False),
        ("#000000", False),
        ("", False),
        (None, False),
        ("not-a-color", False),
    ],
)
def test_is_blue_hex(color: str | None, expected: bool) -> None:
    assert FastVTableHelper._is_blue_hex(color) is expected
