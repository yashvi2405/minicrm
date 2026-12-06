from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.dependencies import get_accessible_lead, get_current_user, get_db
from app.models import FollowUp, User
from app.schemas.core import FollowUpCreate, FollowUpRead, FollowUpUpdate
from app.security import require_csrf

router = APIRouter(prefix="/api/followups", tags=["follow-ups"])


def followup_query(user: User, status_filter: str | None = None):
    query = select(FollowUp).options(selectinload(FollowUp.lead))
    if user.role != "admin":
        query = query.where(FollowUp.assigned_to_id == user.id)
    if status_filter:
        status_filter = status_filter.upper()
        query = query.where(FollowUp.status == status_filter)
    return query


@router.get("", response_model=list[FollowUpRead])
def list_followups(
    status_filter: str | None = Query(default=None, alias="status"),
    lead_id: int | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[FollowUp]:
    query = followup_query(user, status_filter)
    if lead_id is not None:
        query = query.where(FollowUp.lead_id == lead_id)
    return list(db.scalars(query.order_by(FollowUp.due_at, FollowUp.id)))


@router.get("/upcoming", response_model=list[FollowUpRead])
def upcoming_followups(
    days: int = Query(default=7, ge=1, le=90),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[FollowUp]:
    now = datetime.now(timezone.utc)
    return list(
        db.scalars(
            followup_query(user, "PENDING")
            .where(FollowUp.due_at >= now, FollowUp.due_at <= now + timedelta(days=days))
            .order_by(FollowUp.due_at)
        )
    )


@router.get("/overdue", response_model=list[FollowUpRead])
def overdue_followups(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[FollowUp]:
    return list(
        db.scalars(
            followup_query(user, "PENDING")
            .where(FollowUp.due_at < datetime.now(timezone.utc))
            .order_by(FollowUp.due_at)
        )
    )


@router.post(
    "",
    response_model=FollowUpRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_followup(
    payload: FollowUpCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowUp:
    get_accessible_lead(payload.lead_id, db, user)
    assigned_id = payload.assigned_to_id if user.role == "admin" and payload.assigned_to_id else user.id
    assignee = db.get(User, assigned_id)
    if assignee is None or not assignee.is_active:
        raise HTTPException(status_code=400, detail="Assignee must be an active user")
    followup = FollowUp(
        lead_id=payload.lead_id,
        assigned_to_id=assigned_id,
        created_by_id=user.id,
        due_at=payload.due_at,
        note=payload.note.strip(),
    )
    db.add(followup)
    db.commit()
    db.refresh(followup)
    return followup


@router.get("/{followup_id}", response_model=FollowUpRead)
def get_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowUp:
    followup = db.get(FollowUp, followup_id)
    if followup is None or (user.role != "admin" and followup.assigned_to_id != user.id):
        raise HTTPException(status_code=404, detail="Follow-up not found")
    return followup


@router.patch(
    "/{followup_id}",
    response_model=FollowUpRead,
    dependencies=[Depends(require_csrf)],
)
def update_followup(
    followup_id: int,
    payload: FollowUpUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowUp:
    followup = db.get(FollowUp, followup_id)
    if followup is None or (user.role != "admin" and followup.assigned_to_id != user.id):
        raise HTTPException(status_code=404, detail="Follow-up not found")
    if followup.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending follow-ups can be edited")
    for key, value in payload.model_dump(exclude_unset=True, exclude_none=True).items():
        setattr(followup, key, value.strip() if key == "note" and value else value)
    db.commit()
    db.refresh(followup)
    return followup


def change_followup_status(
    followup_id: int,
    new_status: str,
    db: Session,
    user: User,
) -> FollowUp:
    followup = db.get(FollowUp, followup_id)
    if followup is None or (user.role != "admin" and followup.assigned_to_id != user.id):
        raise HTTPException(status_code=404, detail="Follow-up not found")
    if followup.status != "PENDING":
        raise HTTPException(status_code=409, detail="Only pending follow-ups can be completed or cancelled")
    followup.status = new_status.upper()
    followup.completed_at = datetime.now(timezone.utc) if new_status.upper() == "COMPLETED" else None
    db.commit()
    db.refresh(followup)
    return followup


@router.post(
    "/{followup_id}/complete",
    response_model=FollowUpRead,
    dependencies=[Depends(require_csrf)],
)
def complete_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowUp:
    return change_followup_status(followup_id, "COMPLETED", db, user)


@router.post(
    "/{followup_id}/cancel",
    response_model=FollowUpRead,
    dependencies=[Depends(require_csrf)],
)
def cancel_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> FollowUp:
    return change_followup_status(followup_id, "CANCELLED", db, user)


@router.delete(
    "/{followup_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_followup(
    followup_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    followup = db.get(FollowUp, followup_id)
    if followup is None:
        raise HTTPException(status_code=404, detail="Follow-up not found")
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    db.delete(followup)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
