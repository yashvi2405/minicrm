import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import create_database_engine
from app.main import create_app
from app.models import User
from app.security import hash_password


@pytest.fixture
def application_bundle(monkeypatch):
    from app.config import settings

    monkeypatch.setattr(settings, "admin_email", "")
    monkeypatch.setattr(settings, "admin_password", "")
    database_engine = create_database_engine("sqlite://")
    factory = sessionmaker(bind=database_engine, autoflush=False, expire_on_commit=False)
    application = create_app(database_engine, factory)
    yield application, factory
    database_engine.dispose()


@pytest.fixture
def client(application_bundle):
    application, _factory = application_bundle
    with TestClient(application, base_url="https://testserver") as test_client:
        yield test_client


@pytest.fixture
def users(application_bundle):
    _application, factory = application_bundle
    with factory() as db:
        admin = User(
            email="admin@example.test",
            full_name="Test Admin",
            role="admin",
            password_hash=hash_password("Admin-password-123"),
        )
        employee = User(
            email="employee@example.test",
            full_name="Test Employee",
            role="employee",
            password_hash=hash_password("Employee-password-123"),
        )
        other = User(
            email="other@example.test",
            full_name="Other Employee",
            role="employee",
            password_hash=hash_password("Other-password-123"),
        )
        db.add_all([admin, employee, other])
        db.commit()
        return {"admin": admin.id, "employee": employee.id, "other": other.id}


def login(client: TestClient, email: str, password: str) -> str:
    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 200, response.text
    return client.cookies.get("minicrm_csrf")


def auth_headers(client: TestClient) -> dict[str, str]:
    token = client.cookies.get("minicrm_csrf")
    return {"X-CSRF-Token": token}


@pytest.fixture
def login_as():
    return login


@pytest.fixture
def csrf_headers():
    return auth_headers
