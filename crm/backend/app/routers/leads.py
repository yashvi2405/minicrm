import csv
import io
from datetime import datetime, timezone
from math import ceil

from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.dependencies import get_accessible_lead, get_current_user, get_db
from app.models import AssignmentHistory, Interaction, Lead, StatusHistory, User
from app.schemas.core import (
    AssignmentHistoryRead,
    AssignmentRequest,
    InteractionCreate,
    InteractionRead,
    LeadCreate,
    LeadHistory,
    LeadPage,
    LeadRead,
    LeadUpdate,
    StatusHistoryRead,
    StatusTransition,
)
from app.security import require_csrf
from app.services.leads import build_lead_query

router = APIRouter(prefix="/api/leads", tags=["leads"])
MAX_CSV_BYTES = 2 * 1024 * 1024
MAX_CSV_ROWS = 500
CSV_COLUMN_ALIASES = {
    "name": "contact_name",
    "organization": "company",
    "lead_source": "source",
    "notes": "description",
}
ALLOWED_TRANSITIONS = {
    "NEW": {"CONTACTED", "LOST"},
    "CONTACTED": {"INTERESTED", "LOST"},
    "INTERESTED": {"CONVERTED", "LOST"},
    "CONVERTED": set(),
    "LOST": set(),
}


def parse_lead_csv(contents: bytes) -> list[tuple[int, dict[str, str | None]]]:
    try:
        text = contents.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise HTTPException(status_code=400, detail="CSV must be encoded as UTF-8") from error

    try:
        reader = csv.DictReader(io.StringIO(text, newline=""))
        if not reader.fieldnames:
            raise HTTPException(status_code=400, detail="CSV file is empty or missing a header row")

        normalized_headers = []
        seen_headers = set()
        for header in reader.fieldnames:
            normalized = (header or "").strip().lower().replace(" ", "_")
            normalized = CSV_COLUMN_ALIASES.get(normalized, normalized)
            if normalized in seen_headers:
                raise HTTPException(
                    status_code=400,
                    detail=f"CSV contains a duplicate column: {normalized}",
                )
            seen_headers.add(normalized)
            normalized_headers.append(normalized)
        if "contact_name" not in seen_headers:
            raise HTTPException(
                status_code=400,
                detail="CSV must include a contact_name column (or a name column)",
            )

        rows: list[tuple[int, dict[str, str | None]]] = []
        for row in reader:
            if row is None or all(not (value or "").strip() for value in row.values() if value is not None):
                continue
            if None in row:
                rows.append((reader.line_num, {"__error__": "Row has more values than the header"}))
                continue
            normalized_row = {
                normalized_headers[index]: (value.strip() or None) if value is not None else None
                for index, value in enumerate(row.values())
                if index < len(normalized_headers)
                and normalized_headers[index]
                in {"contact_name", "company", "email", "phone", "source", "description", "value"}
            }
            rows.append((reader.line_num, normalized_row))
            if len(rows) > MAX_CSV_ROWS:
                raise HTTPException(
                    status_code=413,
                    detail=f"CSV cannot contain more than {MAX_CSV_ROWS} data rows",
                )
        return rows
    except csv.Error as error:
        raise HTTPException(status_code=400, detail=f"Could not read CSV: {error}") from error


@router.get("", response_model=LeadPage)
def list_leads(
    q: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    assigned_to_id: int | None = None,
    source: str | None = None,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LeadPage:
    query = build_lead_query(user, q, status_filter, assigned_to_id, source)
    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    items = list(
        db.scalars(
            query.order_by(Lead.updated_at.desc(), Lead.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
    )
    return LeadPage(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        pages=ceil(total / page_size) if total else 0,
    )


@router.post(
    "/import",
    status_code=status.HTTP_200_OK,
    dependencies=[Depends(require_csrf)],
)
async def import_leads_csv(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    if file.filename is None or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Upload a .csv file")
    contents = await file.read(MAX_CSV_BYTES + 1)
    if len(contents) > MAX_CSV_BYTES:
        raise HTTPException(status_code=413, detail="CSV file must be 2 MB or smaller")

    rows = parse_lead_csv(contents)
    validated_rows: list[tuple[int, LeadCreate]] = []
    results: list[dict[str, str | int]] = []
    for row_number, row in rows:
        if "__error__" in row:
            results.append({"row": row_number, "status": "invalid", "message": row["__error__"] or ""})
            continue
        try:
            payload = LeadCreate.model_validate(row)
        except ValidationError as error:
            details = error.errors()
            message = "; ".join(
                f"{'.'.join(str(part) for part in item['loc'])}: {item['msg']}"
                for item in details
            ) or "Row contains invalid lead data"
            results.append({"row": row_number, "status": "invalid", "message": message})
            continue
        validated_rows.append((row_number, payload))

    imported_emails = {
        payload.email for _, payload in validated_rows if payload.email is not None
    }
    existing_emails = set(
        db.scalars(
            select(func.lower(Lead.email)).where(func.lower(Lead.email).in_(imported_emails))
        )
    ) if imported_emails else set()

    seen_emails = set(existing_emails)
    leads_to_create: list[tuple[int, LeadCreate]] = []
    for row_number, payload in validated_rows:
        if payload.email and payload.email in seen_emails:
            results.append({
                "row": row_number,
                "status": "duplicate",
                "message": "A lead with this email already exists",
            })
            continue
        if payload.email:
            seen_emails.add(payload.email)
        leads_to_create.append((row_number, payload))

    try:
        for row_number, payload in leads_to_create:
            assigned_to_id = user.id if user.role != "admin" else None
            lead = Lead(
                **payload.model_dump(exclude={"assigned_to_id"}),
                status="NEW",
                assigned_to_id=assigned_to_id,
                created_by_id=user.id,
            )
            db.add(lead)
            db.flush()
            db.add(StatusHistory(
                lead_id=lead.id,
                old_status=None,
                new_status="NEW",
                changed_by_id=user.id,
            ))
            if assigned_to_id is not None:
                db.add(AssignmentHistory(
                    lead_id=lead.id,
                    previous_assignee_id=None,
                    new_assignee_id=assigned_to_id,
                    assigned_by_id=user.id,
                ))
            results.append({"row": row_number, "status": "created", "lead_id": lead.id})
        db.commit()
    except Exception:
        db.rollback()
        raise

    counts = {
        result_status: sum(item["status"] == result_status for item in results)
        for result_status in ("created", "duplicate", "invalid")
    }
    return {"created": counts["created"], "duplicates": counts["duplicate"], "invalid": counts["invalid"], "results": sorted(results, key=lambda item: int(item["row"]))}


@router.post(
    "",
    response_model=LeadRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_lead(
    payload: LeadCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lead:
    assigned_to_id = payload.assigned_to_id if user.role == "admin" else user.id
    if assigned_to_id is not None:
        assignee = db.get(User, assigned_to_id)
        if assignee is None or not assignee.is_active:
            raise HTTPException(status_code=400, detail="Assignee must be an active user")
        if user.role == "admin" and assignee.role != "employee":
            raise HTTPException(status_code=400, detail="Leads can only be assigned to employees")
    lead = Lead(
        **payload.model_dump(exclude={"assigned_to_id"}),
        status="NEW",
        assigned_to_id=assigned_to_id,
        created_by_id=user.id,
    )
    db.add(lead)
    db.flush()
    db.add(StatusHistory(lead_id=lead.id, old_status=None, new_status="NEW", changed_by_id=user.id))
    if assigned_to_id is not None:
        db.add(
            AssignmentHistory(
                lead_id=lead.id,
                previous_assignee_id=None,
                new_assignee_id=assigned_to_id,
                assigned_by_id=user.id,
            )
        )
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/{lead_id}", response_model=LeadRead)
def get_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lead:
    return get_accessible_lead(lead_id, db, user)


@router.patch(
    "/{lead_id}",
    response_model=LeadRead,
    dependencies=[Depends(require_csrf)],
)
def update_lead(
    lead_id: int,
    payload: LeadUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lead:
    lead = get_accessible_lead(lead_id, db, user)
    for key, value in payload.model_dump(exclude_unset=True).items():
        if key in {"contact_name", "value"} and value is None:
            raise HTTPException(status_code=422, detail=f"{key} cannot be null")
        setattr(lead, key, value)
    db.commit()
    db.refresh(lead)
    return lead


@router.delete(
    "/{lead_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def delete_lead(
    lead_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(get_current_user),
) -> Response:
    if _admin.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    db.delete(lead)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{lead_id}/status",
    response_model=LeadRead,
    dependencies=[Depends(require_csrf)],
)
def transition_status(
    lead_id: int,
    payload: StatusTransition,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lead:
    lead = get_accessible_lead(lead_id, db, user)
    if payload.status not in ALLOWED_TRANSITIONS[lead.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot move a {lead.status} lead to {payload.status}",
        )
    previous = lead.status
    lead.status = payload.status
    db.add(
        StatusHistory(
            lead_id=lead.id,
            old_status=previous,
            new_status=payload.status,
            changed_by_id=user.id,
            note=payload.note,
        )
    )
    db.commit()
    db.refresh(lead)
    return lead


@router.post(
    "/{lead_id}/assign",
    response_model=LeadRead,
    dependencies=[Depends(require_csrf)],
)
def assign_lead(
    lead_id: int,
    payload: AssignmentRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Lead:
    if user.role != "admin":
        raise HTTPException(status_code=403, detail="Administrator access required")
    lead = db.get(Lead, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found")
    assignee_id = payload.assigned_to_id
    if assignee_id is not None:
        assignee = db.get(User, assignee_id)
        if assignee is None or assignee.role != "employee" or not assignee.is_active:
            raise HTTPException(status_code=400, detail="Assignee must be an active employee")
    if lead.assigned_to_id == assignee_id:
        return lead
    db.add(
        AssignmentHistory(
            lead_id=lead.id,
            previous_assignee_id=lead.assigned_to_id,
            new_assignee_id=assignee_id,
            assigned_by_id=user.id,
            note=payload.note,
        )
    )
    lead.assigned_to_id = assignee_id
    db.commit()
    db.refresh(lead)
    return lead


@router.get("/{lead_id}/history", response_model=LeadHistory)
def get_lead_history(
    lead_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> LeadHistory:
    get_accessible_lead(lead_id, db, user)
    statuses = list(
        db.scalars(
            select(StatusHistory)
            .where(StatusHistory.lead_id == lead_id)
            .order_by(StatusHistory.changed_at, StatusHistory.id)
        )
    )
    assignments = list(
        db.scalars(
            select(AssignmentHistory)
            .where(AssignmentHistory.lead_id == lead_id)
            .order_by(AssignmentHistory.assigned_at, AssignmentHistory.id)
        )
    )
    return LeadHistory(statuses=statuses, assignments=assignments)


@router.get("/{lead_id}/interactions", response_model=list[InteractionRead])
def list_interactions(
    lead_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[Interaction]:
    get_accessible_lead(lead_id, db, user)
    return list(
        db.scalars(
            select(Interaction)
            .where(Interaction.lead_id == lead_id)
            .order_by(Interaction.happened_at.desc(), Interaction.id.desc())
        )
    )


@router.post(
    "/{lead_id}/interactions",
    response_model=InteractionRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_interaction(
    lead_id: int,
    payload: InteractionCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Interaction:
    get_accessible_lead(lead_id, db, user)
    interaction = Interaction(
        lead_id=lead_id,
        user_id=user.id,
        kind=payload.kind,
        body=payload.body.strip(),
        happened_at=payload.happened_at or datetime.now(timezone.utc),
    )
    db.add(interaction)
    db.commit()
    db.refresh(interaction)
    return interaction
