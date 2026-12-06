from datetime import datetime, timezone
from decimal import Decimal
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

Role = Literal["admin", "employee"]
LeadStatus = Literal["NEW", "CONTACTED", "INTERESTED", "CONVERTED", "LOST"]
FollowUpStatus = Literal["PENDING", "COMPLETED", "CANCELLED"]
InteractionKind = Literal["CALL", "EMAIL", "MEETING"]


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=12, max_length=72)
    role: Role = "employee"

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required")
        return normalized

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name cannot be blank")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str) -> str:
        if len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class UserUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, min_length=3, max_length=255)
    password: str | None = Field(default=None, min_length=12, max_length=72)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", normalized):
            raise ValueError("A valid email address is required")
        return normalized

    @field_validator("full_name")
    @classmethod
    def normalize_full_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name cannot be blank")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_password_bytes(cls, value: str | None) -> str | None:
        if value is not None and len(value.encode("utf-8")) > 72:
            raise ValueError("Password must be at most 72 UTF-8 bytes")
        return value


class UserRead(ORMModel):
    id: int
    email: str
    full_name: str
    role: Role
    is_active: bool
    created_at: datetime


class LoginRequest(BaseModel):
    email: str
    password: str


class StudentRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_student_email(cls, value: EmailStr) -> str:
        return value.strip().lower()

    @field_validator("full_name")
    @classmethod
    def normalize_student_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Full name cannot be blank")
        return normalized

    @field_validator("password")
    @classmethod
    def validate_student_password(cls, value: str) -> str:
        length = len(value.encode("utf-8"))
        if not 12 <= length <= 72:
            raise ValueError("Password must be 12–72 UTF-8 bytes")
        return value


class StudentLogin(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_student_login_email(cls, value: EmailStr) -> str:
        return value.strip().lower()


class StudentRead(ORMModel):
    id: int
    email: str
    full_name: str
    email_verified_at: datetime


class StudentEnquiryRead(ORMModel):
    id: int
    contact_name: str
    company: str | None
    status: LeadStatus
    description: str | None
    created_at: datetime
    updated_at: datetime


class PublicEnquiryCreate(BaseModel):
    contact_name: str = Field(min_length=1, max_length=160)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=40)
    organization: str | None = Field(default=None, max_length=160)
    program: str | None = Field(default=None, max_length=160)
    message: str | None = Field(default=None, max_length=4000)
    website: str = Field(default="", max_length=500)

    @field_validator("contact_name")
    @classmethod
    def normalize_contact_name(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("Name cannot be blank")
        return normalized

    @field_validator("email")
    @classmethod
    def normalize_public_email(cls, value: EmailStr) -> EmailStr:
        return value.strip().lower()

    @field_validator("phone", "organization", "program", "message")
    @classmethod
    def normalize_optional_fields(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        return normalized or None


class LeadCreate(BaseModel):
    contact_name: str = Field(min_length=1, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default=None, max_length=80)
    description: str | None = None
    value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=12, decimal_places=2)
    assigned_to_id: int | None = None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value.strip()):
            raise ValueError("A valid email address is required")
        return value.strip().lower() if value else value


class LeadUpdate(BaseModel):
    contact_name: str | None = Field(default=None, min_length=1, max_length=160)
    company: str | None = Field(default=None, max_length=160)
    email: str | None = Field(default=None, max_length=255)
    phone: str | None = Field(default=None, max_length=40)
    source: str | None = Field(default=None, max_length=80)
    description: str | None = None
    value: Decimal | None = Field(default=None, ge=0, max_digits=12, decimal_places=2)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value.strip()):
            raise ValueError("A valid email address is required")
        return value.strip().lower() if value else value


class LeadRead(ORMModel):
    id: int
    contact_name: str
    company: str | None
    email: str | None
    phone: str | None
    source: str | None
    description: str | None
    value: Decimal
    status: LeadStatus
    assigned_to_id: int | None
    created_by_id: int
    created_at: datetime
    updated_at: datetime


class LeadPage(BaseModel):
    items: list[LeadRead]
    total: int
    page: int
    page_size: int
    pages: int


class StatusTransition(BaseModel):
    status: LeadStatus
    note: str | None = Field(default=None, max_length=500)


class AssignmentRequest(BaseModel):
    assigned_to_id: int | None
    note: str | None = Field(default=None, max_length=500)


class FollowUpCreate(BaseModel):
    lead_id: int
    due_at: datetime
    note: str = Field(min_length=1, max_length=4000)
    assigned_to_id: int | None = None

    @field_validator("due_at")
    @classmethod
    def normalize_due_at(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class FollowUpUpdate(BaseModel):
    due_at: datetime | None = None
    note: str | None = Field(default=None, min_length=1, max_length=4000)

    @field_validator("due_at")
    @classmethod
    def normalize_due_at(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


class FollowUpRead(ORMModel):
    id: int
    lead_id: int
    assigned_to_id: int
    created_by_id: int
    due_at: datetime
    note: str
    status: FollowUpStatus
    completed_at: datetime | None
    created_at: datetime


class InteractionCreate(BaseModel):
    kind: InteractionKind = "CALL"
    body: str = Field(min_length=1, max_length=10000)
    happened_at: datetime | None = None

    @field_validator("happened_at")
    @classmethod
    def normalize_happened_at(cls, value: datetime | None) -> datetime | None:
        return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value


class InteractionRead(ORMModel):
    id: int
    lead_id: int
    user_id: int
    kind: InteractionKind
    body: str
    happened_at: datetime


class StatusHistoryRead(ORMModel):
    id: int
    lead_id: int
    old_status: str | None
    new_status: str
    changed_by_id: int
    note: str | None
    changed_at: datetime


class AssignmentHistoryRead(ORMModel):
    id: int
    lead_id: int
    previous_assignee_id: int | None
    new_assignee_id: int | None
    assigned_by_id: int
    note: str | None
    assigned_at: datetime


class LeadHistory(BaseModel):
    statuses: list[StatusHistoryRead]
    assignments: list[AssignmentHistoryRead]


class AnalyticsSummary(BaseModel):
    total_leads: int
    open_leads: int
    won_leads: int
    lost_leads: int
    conversion_rate: float
    pipeline_value: Decimal
    overdue_followups: int
    upcoming_followups: int
    leads_by_status: dict[str, int]


class EmployeeAnalytics(BaseModel):
    employee_id: int
    name: str
    email: str
    total_leads: int
    converted_leads: int
    conversion_rate: float
