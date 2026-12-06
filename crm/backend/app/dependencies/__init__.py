"""FastAPI authentication and permission dependencies."""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import User
from app.security import decode_session


def get_db(request: Request):
    factory = getattr(request.app.state, "session_factory", SessionLocal)
    db: Session = factory()
    try:
        yield db
    finally:
        db.close()


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    session = decode_session(request.cookies.get(settings.session_cookie))
    user_id = session.get("uid") if session else None
    if not isinstance(user_id, int):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Cookie"},
        )
    user = db.scalar(select(User).where(User.id == user_id, User.is_active.is_(True)))
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid session")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Administrator access required")
    return user


def get_accessible_lead(lead_id: int, db: Session, user: User):
    from fastapi import HTTPException

    from app.models import Lead

    lead = db.get(Lead, lead_id)
    if lead is None or (user.role != "admin" and lead.assigned_to_id != user.id):
        raise HTTPException(status_code=404, detail="Lead not found")
    return lead
