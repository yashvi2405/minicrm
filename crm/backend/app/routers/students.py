import hashlib
import secrets
import smtplib
import ssl
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.dependencies import get_db
from app.models import Lead, StudentAccount
from app.routers.public import PUBLIC_ENQUIRY_SOURCE, enforce_submission_limit
from app.schemas.core import StudentEnquiryRead, StudentLogin, StudentRead, StudentRegister
from app.security import hash_password, require_csrf, verify_password

router = APIRouter(prefix="/api/student", tags=["student portal"])
STUDENT_SESSION_COOKIE = "minicrm_student_session"
STUDENT_SESSION_MAX_AGE = 60 * 60 * 12
VERIFICATION_LIFETIME = timedelta(hours=24)
student_session_serializer = URLSafeTimedSerializer(
    settings.secret_key,
    salt="minicrm-student-session-v1",
)


def require_email_configuration() -> None:
    if not settings.public_base_url or not settings.smtp_host or not settings.smtp_from_email:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Student verification is unavailable until PUBLIC_BASE_URL and SMTP settings are configured.",
        )
    if not 1 <= settings.smtp_port <= 65535:
        raise HTTPException(status_code=503, detail="SMTP_PORT must be between 1 and 65535.")
    if settings.smtp_username and not settings.smtp_password:
        raise HTTPException(status_code=503, detail="SMTP_PASSWORD is required when SMTP_USERNAME is set.")
    if settings.smtp_use_ssl and settings.smtp_starttls:
        raise HTTPException(status_code=503, detail="Use either SMTP SSL or STARTTLS, not both.")


def send_verification_email(email: str, full_name: str, verification_url: str) -> None:
    require_email_configuration()
    message = EmailMessage()
    message["Subject"] = "Verify your MiniCRM student account"
    message["From"] = settings.smtp_from_email
    message["To"] = email
    message.set_content(
        f"Hello {full_name},\n\n"
        "Use the link below within 24 hours to verify your email and access your enquiries:\n"
        f"{verification_url}\n\n"
        "If you did not request this account, you can ignore this message."
    )

    context = ssl.create_default_context()
    if settings.smtp_use_ssl:
        with smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=10,
            context=context,
        ) as server:
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password)
            server.send_message(message)
        return

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
        if settings.smtp_starttls:
            server.starttls(context=context)
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password)
        server.send_message(message)


def set_student_session(response: Response, student_id: int) -> None:
    token = student_session_serializer.dumps({"student_id": student_id})
    response.set_cookie(
        STUDENT_SESSION_COOKIE,
        token,
        max_age=STUDENT_SESSION_MAX_AGE,
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
        path="/",
    )


def clear_student_session(response: Response) -> None:
    response.delete_cookie(
        STUDENT_SESSION_COOKIE,
        path="/",
        secure=settings.cookie_secure,
        samesite="lax",
    )


def get_current_student(
    request: Request,
    db: Session = Depends(get_db),
) -> StudentAccount:
    token = request.cookies.get(STUDENT_SESSION_COOKIE)
    if token is None:
        raise HTTPException(status_code=401, detail="Student sign-in required")
    try:
        claims = student_session_serializer.loads(token, max_age=STUDENT_SESSION_MAX_AGE)
    except (BadSignature, SignatureExpired) as error:
        raise HTTPException(status_code=401, detail="Student sign-in required") from error
    student_id = claims.get("student_id") if isinstance(claims, dict) else None
    student = db.scalar(
        select(StudentAccount).where(
            StudentAccount.id == student_id,
            StudentAccount.is_active.is_(True),
            StudentAccount.email_verified_at.is_not(None),
        )
    )
    if student is None:
        raise HTTPException(status_code=401, detail="Student sign-in required")
    return student


def verification_url(token: str) -> str:
    return f"{settings.public_base_url}/student/verify?token={quote(token, safe='')}"


@router.post(
    "/auth/register",
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[Depends(require_csrf)],
)
def register_student(
    payload: StudentRegister,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    require_email_configuration()
    if request.client is None:
        raise HTTPException(status_code=400, detail="Could not identify the submitting connection.")
    enforce_submission_limit(
        f"student-register:{request.client.host}",
        request.app.state.public_enquiry_submission_times,
        request.app.state.public_enquiry_submission_lock,
    )

    student = db.scalar(select(StudentAccount).where(StudentAccount.email == str(payload.email)))
    if student is not None and student.email_verified_at is not None:
        return {"message": "If this address needs verification, instructions will be emailed."}

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    if student is None:
        student = StudentAccount(
            email=str(payload.email),
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            verification_token_hash=token_hash,
            verification_expires_at=now + VERIFICATION_LIFETIME,
        )
        db.add(student)
    else:
        student.full_name = payload.full_name
        student.password_hash = hash_password(payload.password)
        student.verification_token_hash = token_hash
        student.verification_expires_at = now + VERIFICATION_LIFETIME

    db.commit()
    try:
        send_verification_email(
            str(payload.email),
            payload.full_name,
            verification_url(token),
        )
    except (smtplib.SMTPException, OSError) as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not send the verification email. Check SMTP settings and try again.",
        ) from error
    return {"message": "If this address needs verification, instructions will be emailed."}


@router.get("/auth/verify")
def verify_student_email(token: str, db: Session = Depends(get_db)) -> dict[str, str]:
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    now = datetime.now(timezone.utc)
    student = db.scalar(
        select(StudentAccount).where(
            StudentAccount.verification_token_hash == token_hash,
            StudentAccount.verification_expires_at > now,
            StudentAccount.is_active.is_(True),
        )
    )
    if student is None:
        raise HTTPException(status_code=400, detail="Verification link is invalid or expired.")

    student.email_verified_at = now
    student.verification_token_hash = None
    student.verification_expires_at = None
    db.commit()
    return {"message": "Email verified. You can now sign in to track your enquiries."}


@router.post(
    "/auth/login",
    response_model=StudentRead,
    dependencies=[Depends(require_csrf)],
)
def login_student(
    payload: StudentLogin,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> StudentAccount:
    if request.client is None:
        raise HTTPException(status_code=400, detail="Could not identify the submitting connection.")
    enforce_submission_limit(
        f"student-login:{request.client.host}",
        request.app.state.public_enquiry_submission_times,
        request.app.state.public_enquiry_submission_lock,
    )
    student = db.scalar(
        select(StudentAccount).where(
            StudentAccount.email == str(payload.email),
            StudentAccount.is_active.is_(True),
        )
    )
    if student is None or not verify_password(payload.password, student.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if student.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Verify your email before signing in.")
    set_student_session(response, student.id)
    return student


@router.post("/auth/logout", status_code=204, dependencies=[Depends(require_csrf)])
def logout_student(response: Response) -> Response:
    clear_student_session(response)
    response.status_code = 204
    return response


@router.get("/auth/me", response_model=StudentRead)
def current_student(student: StudentAccount = Depends(get_current_student)) -> StudentAccount:
    return student


@router.get("/enquiries", response_model=list[StudentEnquiryRead])
def list_student_enquiries(
    db: Session = Depends(get_db),
    student: StudentAccount = Depends(get_current_student),
) -> list[Lead]:
    return list(
        db.scalars(
            select(Lead)
            .where(
                Lead.email == student.email,
                Lead.source == PUBLIC_ENQUIRY_SOURCE,
            )
            .order_by(Lead.created_at.desc(), Lead.id.desc())
        )
    )
