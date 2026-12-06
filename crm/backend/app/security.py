import secrets
from typing import Any

import bcrypt
from fastapi import HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.config import settings

serializer = URLSafeTimedSerializer(settings.secret_key, salt="minicrm-auth-v1")


def hash_password(password: str) -> str:
    encoded_password = password.encode("utf-8")
    if len(encoded_password) > 72:
        raise ValueError("Password must be at most 72 UTF-8 bytes")
    return bcrypt.hashpw(encoded_password, bcrypt.gensalt(rounds=12)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        encoded_password = password.encode("utf-8")
        if len(encoded_password) > 72:
            return False
        return bcrypt.checkpw(encoded_password, password_hash.encode("ascii"))
    except (ValueError, TypeError, UnicodeEncodeError):
        return False


def encode_session(user_id: int | None, csrf_token: str | None = None) -> tuple[str, str]:
    token = csrf_token or secrets.token_urlsafe(32)
    return serializer.dumps({"uid": user_id, "csrf": token}), token


def decode_session(cookie: str | None) -> dict[str, Any] | None:
    if not cookie:
        return None
    try:
        data = serializer.loads(cookie, max_age=settings.session_max_age)
    except (BadSignature, SignatureExpired):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("csrf"), str):
        return None
    return data


def set_session_cookies(
    response: Response,
    user_id: int | None,
    csrf_token: str | None = None,
) -> str:
    session_cookie, csrf_token = encode_session(user_id, csrf_token)
    common = {
        "max_age": settings.session_max_age,
        "secure": settings.cookie_secure,
        "samesite": "lax",
        "path": "/",
    }
    response.set_cookie(
        settings.session_cookie,
        session_cookie,
        httponly=True,
        **common,
    )
    response.set_cookie(
        settings.csrf_cookie,
        csrf_token,
        httponly=False,
        **common,
    )
    return csrf_token


def clear_session_cookies(response: Response) -> None:
    response.delete_cookie(settings.session_cookie, path="/", secure=settings.cookie_secure, samesite="lax")
    response.delete_cookie(settings.csrf_cookie, path="/", secure=settings.cookie_secure, samesite="lax")


async def require_csrf(request: Request) -> None:
    session_data = decode_session(request.cookies.get(settings.session_cookie))
    csrf_cookie = request.cookies.get(settings.csrf_cookie)
    submitted = request.headers.get("x-csrf-token")
    if submitted is None and "application/x-www-form-urlencoded" in request.headers.get(
        "content-type", ""
    ):
        form = await request.form()
        submitted = str(form.get("_csrf", ""))
    if (
        session_data is None
        or not csrf_cookie
        or not secrets.compare_digest(csrf_cookie, session_data["csrf"])
        or not submitted
        or not secrets.compare_digest(submitted, session_data["csrf"])
    ):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF token missing or invalid",
        )
