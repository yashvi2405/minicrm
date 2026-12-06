from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.dependencies import get_db, require_admin
from app.dependencies import get_current_user
from app.models import FollowUp, Interaction, Lead, User
from app.schemas.core import AnalyticsSummary, EmployeeAnalytics, FollowUpRead, LeadRead


router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary", response_model=AnalyticsSummary)
def summary(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> AnalyticsSummary:
    lead_filter = [] if user.role == "admin" else [Lead.assigned_to_id == user.id]
    followup_filter = [] if user.role == "admin" else [FollowUp.assigned_to_id == user.id]
    counts = dict(
        db.execute(
            select(Lead.status, func.count(Lead.id))
            .where(*lead_filter)
            .group_by(Lead.status)
        ).all()
    )
    total = sum(counts.values())
    open_statuses = {"NEW", "CONTACTED", "INTERESTED"}
    pipeline_value = db.scalar(
        select(func.coalesce(func.sum(Lead.value), 0)).where(
            *lead_filter, Lead.status.in_(open_statuses)
        )
    ) or Decimal("0")
    now = datetime.now(timezone.utc)
    pending = [*followup_filter, FollowUp.status == "PENDING"]
    overdue = db.scalar(
        select(func.count(FollowUp.id)).where(*pending, FollowUp.due_at < now)
    ) or 0
    upcoming = db.scalar(
        select(func.count(FollowUp.id)).where(
            *pending,
            FollowUp.due_at >= now,
            FollowUp.due_at <= now + timedelta(days=7),
        )
    ) or 0
    return AnalyticsSummary(
        total_leads=total,
        open_leads=sum(counts.get(item, 0) for item in open_statuses),
        won_leads=counts.get("CONVERTED", 0),
        lost_leads=counts.get("LOST", 0),
        conversion_rate=round(counts.get("CONVERTED", 0) / total * 100, 2) if total else 0.0,
        pipeline_value=pipeline_value,
        overdue_followups=overdue,
        upcoming_followups=upcoming,
        leads_by_status={
            key: counts.get(key, 0)
            for key in ("NEW", "CONTACTED", "INTERESTED", "CONVERTED", "LOST")
        },
    )


@router.get("/employees", response_model=list[EmployeeAnalytics])
def employee_analytics(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[EmployeeAnalytics]:
    employees = list(
        db.scalars(select(User).where(User.role == "employee").order_by(User.full_name))
    )
    result: list[EmployeeAnalytics] = []
    for employee in employees:
        total = db.scalar(
            select(func.count(Lead.id)).where(Lead.assigned_to_id == employee.id)
        ) or 0
        converted = db.scalar(
            select(func.count(Lead.id)).where(
                Lead.assigned_to_id == employee.id,
                Lead.status == "CONVERTED",
            )
        ) or 0
        result.append(
            EmployeeAnalytics(
                employee_id=employee.id,
                name=employee.full_name,
                email=employee.email,
                total_leads=total,
                converted_leads=converted,
                conversion_rate=round(converted / total * 100, 2) if total else 0.0,
            )
        )
    return result


@router.get("/dashboard")
def dashboard_data(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    lead_filter = [] if user.role == "admin" else [Lead.assigned_to_id == user.id]
    followup_filter = [] if user.role == "admin" else [FollowUp.assigned_to_id == user.id]
    activity_filter = [] if user.role == "admin" else [Lead.assigned_to_id == user.id]

    status_counts = dict(
        db.execute(
            select(Lead.status, func.count(Lead.id))
            .where(*lead_filter)
            .group_by(Lead.status)
        ).all()
    )
    activity_counts = dict(
        db.execute(
            select(Interaction.kind, func.count(Interaction.id))
            .join(Lead, Interaction.lead_id == Lead.id)
            .where(*activity_filter)
            .group_by(Interaction.kind)
        ).all()
    )
    now = datetime.now(timezone.utc)
    recent_leads = list(
        db.scalars(
            select(Lead)
            .where(*lead_filter)
            .order_by(Lead.created_at.desc(), Lead.id.desc())
            .limit(5)
        )
    )
    upcoming = list(
        db.scalars(
            select(FollowUp)
            .options(selectinload(FollowUp.lead))
            .where(
                *followup_filter,
                FollowUp.status == "PENDING",
                FollowUp.due_at >= now,
            )
            .order_by(FollowUp.due_at)
            .limit(5)
        )
    )
    recent_meeting_rows = db.execute(
        select(Interaction, Lead.contact_name, User.full_name)
        .join(Lead, Interaction.lead_id == Lead.id)
        .join(User, Interaction.user_id == User.id)
        .where(*activity_filter, Interaction.kind == "MEETING")
        .order_by(Interaction.happened_at.desc(), Interaction.id.desc())
        .limit(4)
    ).all()

    first_day = now.date() - timedelta(days=6)
    weekly_interactions = list(
        db.scalars(
            select(Interaction)
            .join(Lead, Interaction.lead_id == Lead.id)
            .where(
                *activity_filter,
                Interaction.happened_at >= datetime.combine(
                    first_day, datetime.min.time(), tzinfo=timezone.utc
                ),
            )
        )
    )
    weekly_counts = {
        (first_day + timedelta(days=offset)).isoformat(): {"calls": 0, "emails": 0}
        for offset in range(7)
    }
    for interaction in weekly_interactions:
        counts_for_day = weekly_counts.get(interaction.happened_at.date().isoformat())
        if counts_for_day is None:
            continue
        if interaction.kind == "CALL":
            counts_for_day["calls"] += 1
        elif interaction.kind == "EMAIL":
            counts_for_day["emails"] += 1

    summary_data = summary(db, user).model_dump(mode="json")
    employees = []
    if user.role == "admin":
        employees = [
            item.model_dump(mode="json")
            for item in employee_analytics(db, user)
        ]

    return {
        "summary": summary_data,
        "leads_by_status": status_counts,
        "activity_counts": activity_counts,
        "weekly_activity": [
            {
                "date": date,
                "day": datetime.fromisoformat(date).strftime("%a"),
                **counts,
            }
            for date, counts in weekly_counts.items()
        ],
        "recent_leads": [
            LeadRead.model_validate(lead).model_dump(mode="json")
            for lead in recent_leads
        ],
        "upcoming_followups": [
            {
                **FollowUpRead.model_validate(item).model_dump(mode="json"),
                "lead_name": item.lead.contact_name,
            }
            for item in upcoming
        ],
        "recent_meetings": [
            {
                "id": interaction.id,
                "lead_id": interaction.lead_id,
                "lead_name": lead_name,
                "employee_name": employee_name,
                "happened_at": interaction.happened_at.isoformat(),
            }
            for interaction, lead_name, employee_name in recent_meeting_rows
        ],
        "employees": employees,
    }
