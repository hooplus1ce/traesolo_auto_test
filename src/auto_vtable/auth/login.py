"""SCM login: solve the numeric captcha via ddddocr, then sign in.

Uses the application config (``HL_BASE_URL`` / ``HL_USERNAME`` /
``HL_PASSWORD``) so credentials never appear in source.
"""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

import ddddocr
import httpx

from auto_vtable.config import AppSettings, settings
from auto_vtable.exceptions import LoginError
from auto_vtable.logging import logger

if TYPE_CHECKING:
    from DrissionPage.items import ChromiumTab


_DEFAULT_HEADERS = {
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "Pragma": "no-cache",
    "Sec-Fetch-Dest": "image",
    "Sec-Fetch-Mode": "no-cors",
    "Sec-Fetch-Site": "same-origin",
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/149.0.0.0 Safari/537.36"
    ),
    "sec-ch-ua": '"Google Chrome";v="149", "Chromium";v="149", "Not)A;Brand";v="24"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"Windows"',
}


def fetch_login_cookies(cfg: AppSettings | None = None) -> list[dict[str, str]]:
    """Run the SCM login flow and return cookies in DrissionPage format.

    Args:
        cfg: optional override; defaults to the global :data:`settings`.

    Returns:
        Cookies suitable for ``tab.set.cookies(...)``.

    Raises:
        LoginError: when the OCR step or the signin endpoint reports failure.
    """
    cfg = cfg or settings
    base_url = cfg.base_url.rstrip("/")

    ocr = ddddocr.DdddOcr(show_ad=False)
    ocr.set_ranges("0123456789")

    headers = {
        **_DEFAULT_HEADERS,
        "Origin": base_url,
        "Referer": f"{base_url}/meLogin.do?",
    }
    cookies = {"SESSION": str(uuid.uuid4())}

    with httpx.Client(base_url=base_url) as client:
        captcha_resp = client.get(
            "/validateCode.json",
            headers=headers,
            cookies=cookies,
            params={"key": "regValidateCode"},
        )
        if captcha_resp.status_code != 200:
            raise LoginError(f"Captcha request failed: HTTP {captcha_resp.status_code}")
        code = ocr.classification(captcha_resp.read())
        logger.info("Captcha decoded: {}", code)

        signin_headers = {**headers, "Accept": "*/*"}
        signin_resp = client.post(
            "/signin.html",
            headers=signin_headers,
            cookies=cookies,
            data={
                "username": cfg.username,
                "userpwd": cfg.password.get_secret_value(),
                "vcode": code,
            },
        )
        try:
            payload = signin_resp.json()
        except ValueError as exc:
            raise LoginError(f"Signin returned non-JSON body: {signin_resp.text!r}") from exc

        logger.debug("Signin payload: {}", payload)
        if not signin_resp.cookies:
            raise LoginError(f"Signin succeeded HTTP-wise but issued no cookies: {payload}")

        return [{"name": k, "value": v} for k, v in signin_resp.cookies.items()]


def inject_login_cookies(
    tab: ChromiumTab,
    cfg: AppSettings | None = None,
) -> ChromiumTab:
    """Set login cookies on ``tab`` and refresh.

    The first ``tab.get`` is required so the browser establishes the
    same-origin context; otherwise DrissionPage drops cookies whose
    ``path`` does not match the about:blank tab.
    """
    cfg = cfg or settings
    cookies = fetch_login_cookies(cfg)
    tab.get(f"{cfg.base_url.rstrip('/')}/scm-static/scm-admin/scm-admin/#/")
    tab.set.cookies(cookies)
    tab.refresh()
    return tab
