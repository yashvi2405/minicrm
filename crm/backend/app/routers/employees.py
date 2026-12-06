from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.dependencies import get_db, require_admin
from app.models import User
from app.schemas.core import UserCreate, UserRead, UserUpdate
from app.security import hash_password, require_csrf

router = APIRouter(prefix="/api/employees", tags=["employees"])


@router.get("", response_model=list[UserRead])
def list_employees(
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> list[User]:
    return list(db.scalars(select(User).where(User.role == "employee").order_by(User.full_name)))


@router.get("/{employee_id}", response_model=UserRead)
def get_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> User:
    employee = db.get(User, employee_id)
    if employee is None or employee.role != "employee":
        raise HTTPException(status_code=404, detail="Employee not found")
    return employee


@router.post(
    "",
    response_model=UserRead,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
)
def create_employee(
    payload: UserCreate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> User:
    if db.scalar(select(User.id).where(User.email == payload.email)):
        raise HTTPException(status_code=409, detail="Email is already registered")
    user = User(
        email=payload.email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role="employee",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.patch(
    "/{employee_id}",
    response_model=UserRead,
    dependencies=[Depends(require_csrf)],
)
def update_employee(
    employee_id: int,
    payload: UserUpdate,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> User:
    employee = db.get(User, employee_id)
    if employee is None or employee.role != "employee":
        raise HTTPException(status_code=404, detail="Employee not found")
    changes = payload.model_dump(exclude_unset=True)
    if any(value is None for value in changes.values()):
        raise HTTPException(status_code=422, detail="Employee fields cannot be null")
    if "email" in changes and db.scalar(
        select(User.id).where(User.email == changes["email"], User.id != employee_id)
    ):
        raise HTTPException(status_code=409, detail="Email is already registered")
    if "password" in changes:
        employee.password_hash = hash_password(changes.pop("password"))
    for key, value in changes.items():
        setattr(employee, key, value)
    db.commit()
    db.refresh(employee)
    return employee


@router.patch(
    "/{employee_id}/active",
    response_model=UserRead,
    dependencies=[Depends(require_csrf)],
)
def set_employee_active(
    employee_id: int,
    active: bool,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin),
) -> User:
    employee = db.get(User, employee_id)
    if employee is None or employee.role != "employee":
        raise HTTPException(status_code=404, detail="Employee not found")
    if employee.id == admin.id and not active:
        raise HTTPException(status_code=400, detail="You cannot deactivate your own account")
    employee.is_active = active
    db.commit()
    db.refresh(employee)
    return employee


@router.delete(
    "/{employee_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
)
def deactivate_employee(
    employee_id: int,
    db: Session = Depends(get_db),
    _admin: User = Depends(require_admin),
) -> Response:
    employee = db.get(User, employee_id)
    if employee is None or employee.role != "employee":
        raise HTTPException(status_code=404, detail="Employee not found")
    employee.is_active = False
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
