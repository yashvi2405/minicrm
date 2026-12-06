from sqlalchemy import text

from app.database import DATABASE_URL, engine


def test_database_health_query() -> None:
    with engine.connect() as connection:
        result = connection.execute(text("SELECT 1")).scalar_one()

    assert result == 1


def test_database_uses_sqlite_for_development() -> None:
    assert DATABASE_URL.startswith("sqlite")


def test_sqlite_foreign_keys_are_enabled() -> None:
    with engine.connect() as connection:
        foreign_keys_enabled = connection.execute(
            text("PRAGMA foreign_keys")
        ).scalar_one()

    assert foreign_keys_enabled == 1
