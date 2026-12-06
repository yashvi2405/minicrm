import logging

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_current_user, get_db
from app.models import User
from app.schemas.core import LoginRequest, UserRead
from app.security import (
    decode_session,
    hash_password,
    require_csrf,
    set_session_cookies,
    clear_session_cookies,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])
logger = logging.getLogger(__name__)


@router.get("/csrf")
def csrf_token(request: Request, response: Response) -> dict[str, str]:
    existing = decode_session(request.cookies.get(settings.session_cookie))
    if existing is None:
        token = set_session_cookies(response, None)
    else:
        token = existing["csrf"]
    return {"csrf_token": token}


@router.post("/login", response_model=UserRead, dependencies=[Depends(require_csrf)])
def login(
    payload: LoginRequest,
    response: Response,
    db: Session = Depends(get_db),
) -> User:
    email = payload.email.strip().lower()
    user = db.scalar(select(User).where(User.email == email, User.is_active.is_(True)))
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )
    set_session_cookies(response, user.id)
    return user


@router.post("/logout", status_code=204, dependencies=[Depends(require_csrf)])
def logout(response: Response) -> Response:
    clear_session_cookies(response)
    response.status_code = 204
    return response


@router.get("/me", response_model=UserRead)
def me(user: User = Depends(get_current_user)) -> User:
    return user


def create_bootstrap_admin(db: Session) -> None:
    if not settings.admin_email or not settings.admin_password:
        return
    if len(settings.admin_password) < 12 or len(settings.admin_password.encode("utf-8")) > 72:
        logger.error(
            "Admin bootstrap skipped: ADMIN_PASSWORD must be 12–72 UTF-8 bytes. "
            "Set a valid value in .env or run `python -m app.create_admin`."
        )
        return
    email = settings.admin_email.strip().lower()
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        db.add(
            User(
                email=email,
                full_name="Administrator",
                role="admin",
                password_hash=hash_password(settings.admin_password),
            )
        )
        db.commit()
    elif user.role != "admin":
        user.role = "admin"
        db.commit()


def html_login_response(
    email: str,
    password: str,
    db: Session,
) -> RedirectResponse:
    user = db.scalar(select(User).where(User.email == email.strip().lower(), User.is_active.is_(True)))
    if user is None or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")
    redirect = RedirectResponse("/dashboard", status_code=303)
    set_session_cookies(redirect, user.id)
    return redirect
