"""Авторизация редактора: общий токен, подписанная cookie и CSRF-защита."""
from __future__ import annotations

import hmac

from fastapi import HTTPException, Request
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

COOKIE_NAME = "aksio_session"
CSRF_COOKIE_NAME = "aksio_csrf"


def serializer(secret: str) -> URLSafeTimedSerializer:
    return URLSafeTimedSerializer(secret, salt="aksio-editor")


def check_token(supplied: str, expected: str) -> bool:
    return hmac.compare_digest(supplied.encode(), expected.encode())


def issue_session(secret: str, csrf_token: str) -> str:
    return serializer(secret).dumps({"role": "editor", "csrf": csrf_token})


def require_editor(request: Request) -> None:
    cfg = request.app.state.config["auth"]
    raw = request.cookies.get(COOKIE_NAME)
    if not raw:
        raise HTTPException(status_code=401, detail="authentication required")
    try:
        data = serializer(cfg["secret_key"]).loads(raw, max_age=cfg.get("session_max_age", 3600))
    except (BadSignature, SignatureExpired):
        raise HTTPException(status_code=401, detail="invalid or expired session")
    if data.get("role") != "editor":
        raise HTTPException(status_code=403, detail="forbidden")

    if request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        cookie_token = request.cookies.get(CSRF_COOKIE_NAME, "")
        header_token = request.headers.get("X-CSRF-Token", "")
        session_token = data.get("csrf", "")
        if not cookie_token or not header_token or not session_token:
            raise HTTPException(status_code=403, detail="CSRF token required")
        if not (hmac.compare_digest(cookie_token, header_token)
                and hmac.compare_digest(cookie_token, session_token)):
            raise HTTPException(status_code=403, detail="invalid CSRF token")
