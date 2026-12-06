from collections import deque
from time import monotonic
from typing import ContextManager

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_db
from app.models import Lead, StatusHistory, User
from app.schemas.core import PublicEnquiryCreate

router = APIRouter(prefix="/api/public", tags=["public enquiries"])
PUBLIC_ENQUIRY_SOURCE = "Website enquiry form"
RATE_LIMIT_WINDOW_SECONDS = 600
MAX_SUBMISSIONS_PER_WINDOW = 5
MAX_RATE_LIMIT_BUCKETS = 10_000


def enforce_submission_limit(
    client_key: str,
    submission_times: dict[str, deque[float]],
    submission_lock: ContextManager[None],
) -> None:
    now = monotonic()
    cutoff = now - RATE_LIMIT_WINDOW_SECONDS
    with submission_lock:
        recent = submission_times.get(client_key)
        if recent is not None:
            while recent and recent[0] <= cutoff:
                recent.popleft()
        else:
            recent = deque()

        if len(recent) >= MAX_SUBMISSIONS_PER_WINDOW:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests from this connection. Please try again later.",
            )
        if not recent and client_key not in submission_times:
            if len(submission_times) >= MAX_RATE_LIMIT_BUCKETS:
                for key, timestamps in list(submission_times.items()):
                    while timestamps and timestamps[0] <= cutoff:
                        timestamps.popleft()
                    if not timestamps:
                        del submission_times[key]
                if len(submission_times) >= MAX_RATE_LIMIT_BUCKETS:
                    raise HTTPException(
                        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                        detail="Enquiry form is temporarily unavailable. Please try again later.",
                    )

        recent.append(now)
        submission_times[client_key] = recent


@router.post("/enquiries", status_code=status.HTTP_201_CREATED)
def submit_public_enquiry(
    payload: PublicEnquiryCreate,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if payload.website:
        raise HTTPException(status_code=400, detail="Enquiry could not be submitted")
    if request.client is None:
        raise HTTPException(status_code=400, detail="Could not identify the submitting connection")
    enforce_submission_limit(
        request.client.host,
        request.app.state.public_enquiry_submission_times,
        request.app.state.public_enquiry_submission_lock,
    )

    administrator = db.scalar(
        select(User)
        .where(User.role == "admin", User.is_active.is_(True))
        .order_by(User.id)
        .limit(1)
    )
    if administrator is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The admissions enquiry form is not configured yet.",
        )

    notes = []
    if payload.program:
        notes.append(f"Program of interest: {payload.program}")
    if payload.message:
        notes.append(payload.message)
    lead = Lead(
        contact_name=payload.contact_name,
        company=payload.organization,
        email=str(payload.email),
        phone=payload.phone,
        source=PUBLIC_ENQUIRY_SOURCE,
        description="\n\n".join(notes) or None,
        status="NEW",
        assigned_to_id=None,
        created_by_id=administrator.id,
    )
    db.add(lead)
    db.flush()
    db.add(
        StatusHistory(
            lead_id=lead.id,
            old_status=None,
            new_status="NEW",
            changed_by_id=administrator.id,
        )
    )
    db.commit()
    return {"message": "Thanks for your enquiry. The admissions team will be in touch."}
