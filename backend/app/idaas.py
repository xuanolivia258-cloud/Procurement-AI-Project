"""Verify the same IDaaS browser session as the CARI DSTE application."""

import re
import ssl
from functools import lru_cache
from urllib.parse import urlencode

import httpx
from fastapi import HTTPException, Request

from .config import settings
from .schemas import Actor


# A browser's same-host cookies may only go to this fixed HTTPS verifier.
ORIGIN = "https://cari.rnd.huawei.com"
HOSTS = ("cari.rnd.huawei.com", "cari.rnd.huawei.com:443")
SESSION_URL = ORIGIN + "/digitalOperation/rest/v1/getSession"
LOGIN_URL = "https://login.huawei.com/login1/"


def check_configuration() -> None:
    if (
        settings.site_url.rstrip("/") != ORIGIN + "/ai_procurement"
        or not settings.session_cookie_secure
        or settings.session_cookie_path != "/ai_procurement"
        or settings.session_secret.get_secret_value() in ("", "dev-only-change-me")
        or settings.session_secret.get_secret_value().startswith("replace-with-")
    ):
        raise HTTPException(503, detail={
            "code": "IDAAS_NOT_CONFIGURED",
            "message": "Check the CARI site URL and secure procurement session settings.",
        })


def login_url() -> str:
    check_configuration()
    target = settings.site_url.rstrip("/") + "/api/auth/idaas/return"
    return LOGIN_URL + "?" + urlencode({"redirect": target})


def _name(value: object) -> str:
    return value.strip()[:200] if isinstance(value, str) else ""


def _verified_actor(response: httpx.Response) -> Actor | None:
    body = response.json()
    if not isinstance(body, dict):
        raise ValueError("Invalid session response")
    if response.status_code == 401 and body.get("status") == "failed" and body.get("msg") == "Need a valid login!":
        return None
    if response.status_code != 200 or body.get("status") != "success" or "result" not in body:
        raise ValueError("Session check failed")
    profile = body["result"]
    if profile is None:
        return None
    uid = profile.get("uid") if isinstance(profile, dict) else None
    if not isinstance(uid, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", uid.strip()):
        raise ValueError("Missing or invalid IDaaS account")
    account = uid.strip().lower()
    display = profile.get("displayName")
    if isinstance(display, list):
        display = display[0] if display else None
    name = _name(display).split("=", 1)[-1].strip() or _name(profile.get("cn"))
    english = _name(profile.get("givenName"))
    return Actor(id=account, name=name or english or account, name_en=english or None, role="member")


@lru_cache(maxsize=1)
def _tls_context() -> ssl.SSLContext:
    # Use the host CA store, including the enterprise roots installed in the image.
    return ssl.create_default_context()


def current_actor(request: Request) -> Actor | None:
    check_configuration()
    if request.headers.get("host", "").lower() not in HOSTS:
        return None
    if request.session.get("idaas_signed_out"):
        return None
    if request.method not in ("GET", "HEAD", "OPTIONS") and request.headers.get("origin", ORIGIN) != ORIGIN:
        raise HTTPException(403, detail={"code": "INVALID_ORIGIN", "message": "Invalid request origin."})

    # Preserve raw values and duplicate SSO cookie names. Omit our own signed
    # session and never forward caller-supplied identity or authorization headers.
    cookies = [
        part.strip() for header in request.headers.getlist("cookie") for part in header.split(";")
        if "=" in part and part.partition("=")[0].strip() != settings.session_cookie_name
    ]
    if not cookies:
        return None
    try:
        # One request, one cookie jar. No redirects, ambient proxies or shared user state.
        response = httpx.get(
            SESSION_URL,
            headers={"Cookie": "; ".join(cookies), "Accept": "application/json", "Cache-Control": "no-store"},
            timeout=5.0, verify=_tls_context(), trust_env=False, follow_redirects=False,
        )
        return _verified_actor(response)
    except (httpx.HTTPError, ValueError, OSError):
        # A failed verifier cannot grant access or trigger another login loop.
        raise HTTPException(503, detail={
            "code": "IDAAS_UNAVAILABLE", "message": "Unable to verify the IDaaS session.",
        }) from None
