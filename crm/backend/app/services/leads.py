"""Reusable lead queries shared by API and server-rendered pages."""

from sqlalchemy import or_, select

from app.models import Lead, User


def build_lead_query(
    user: User,
    q: str | None = None,
    status_filter: str | None = None,
    assigned_to_id: int | None = None,
    source_filter: str | None = None,
):
    query = select(Lead)
    if user.role != "admin":
        query = query.where(Lead.assigned_to_id == user.id)
    elif assigned_to_id is not None:
        query = query.where(Lead.assigned_to_id == assigned_to_id)
    if status_filter:
        query = query.where(Lead.status == status_filter)
    if source_filter:
        query = query.where(Lead.source.ilike(f"%{source_filter.strip()}%"))
    if q and q.strip():
        term = f"%{q.strip()}%"
        query = query.where(
            or_(
                Lead.contact_name.ilike(term),
                Lead.company.ilike(term),
                Lead.email.ilike(term),
                Lead.phone.ilike(term),
            )
        )
    return query
