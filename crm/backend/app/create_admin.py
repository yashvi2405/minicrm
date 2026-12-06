from getpass import getpass

from sqlalchemy import select

from app.database import Base, SessionLocal, engine
from app.models import User
from app.security import hash_password


def create_admin(email: str, password: str) -> None:
    normalized_email = email.strip().lower()
    if not normalized_email or "@" not in normalized_email:
        raise ValueError("Enter a valid email address.")
    password_bytes = len(password.encode("utf-8"))
    if not 12 <= password_bytes <= 72:
        raise ValueError("Password must be between 12 and 72 UTF-8 bytes.")

    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        existing = db.scalar(select(User).where(User.email == normalized_email))
        if existing is not None:
            raise ValueError("An account with that email already exists.")
        db.add(
            User(
                email=normalized_email,
                full_name="Administrator",
                password_hash=hash_password(password),
                role="admin",
                is_active=True,
            )
        )
        db.commit()


def main() -> None:
    print("Create a MiniCRM administrator account.")
    email = input("Admin email: ").strip()
    password = getpass("Password (12–72 UTF-8 bytes): ")
    confirmation = getpass("Confirm password: ")
    if password != confirmation:
        raise SystemExit("Passwords did not match; no account was created.")
    try:
        create_admin(email, password)
    except ValueError as error:
        raise SystemExit(str(error)) from error
    print("Administrator created. Start the server and sign in at /login.")


if __name__ == "__main__":
    main()
