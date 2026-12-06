import os
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import DateTime, create_engine, event
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.types import TypeDecorator

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_database_url(database_url: str | None) -> str:
    if not database_url:
        return f"sqlite:///{(PROJECT_ROOT / 'minicrm.db').as_posix()}"
    parsed_url = make_url(database_url)
    if parsed_url.get_backend_name() != "sqlite" or not parsed_url.database:
        return database_url
    database_path = Path(parsed_url.database)
    if parsed_url.database == ":memory:" or database_path.is_absolute():
        return database_url
    return parsed_url.set(database=str((PROJECT_ROOT / database_path).resolve())).render_as_string(
        hide_password=False
    )


DATABASE_URL = resolve_database_url(os.getenv("DATABASE_URL"))


class Base(DeclarativeBase):
    """Base class inherited by every SQLAlchemy model."""


class UTCDateTime(TypeDecorator[datetime]):
    """Persist datetimes consistently and restore UTC when SQLite drops tzinfo."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


def create_database_engine(database_url: str) -> Engine:
    options: dict[str, object] = {
        "connect_args": {"check_same_thread": False} if database_url.startswith("sqlite") else {},
    }
    if database_url in {"sqlite://", "sqlite:///:memory:"}:
        options["poolclass"] = StaticPool
    database_engine = create_engine(database_url, **options)

    @event.listens_for(database_engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record) -> None:
        if database_engine.dialect.name == "sqlite":
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return database_engine


engine = create_database_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Provide a SQLAlchemy session and close it after the request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

