from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from sqlalchemy.engine import make_url

from app.config import settings
from app.database import PROJECT_ROOT, resolve_database_url
from app.models import Lead, StudentAccount, User
from app.security import hash_password


def test_relative_sqlite_database_url_uses_project_root():
    resolved = resolve_database_url("sqlite:///./minicrm.db")
    database_path = Path(make_url(resolved).database)
    assert database_path == (PROJECT_ROOT / "minicrm.db").resolve()


def test_synthetic_sample_csv_is_served_as_csv(client):
    response = client.get("/sample-leads.csv")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert response.content.startswith(b"contact_name,company,email")
    assert b"example.test" in response.content


def test_public_enquiry_creates_new_lead_and_limits_spam(client, users, login_as):
    invalid_email = client.post(
        "/api/public/enquiries",
        json={"contact_name": "Invalid Email", "email": "not-an-email"},
    )
    assert invalid_email.status_code == 422

    honeypot = client.post(
        "/api/public/enquiries",
        json={
            "contact_name": "Bot",
            "email": "bot@example.com",
            "website": "filled by bot",
        },
    )
    assert honeypot.status_code == 400

    payload = {
        "contact_name": "Public Enquiry Student",
        "email": "new.student@example.com",
        "phone": "555-0155",
        "organization": "Northstar School",
        "program": "Computer Science",
        "message": "Please send program information.",
    }
    response = client.post("/api/public/enquiries", json=payload)
    assert response.status_code == 201, response.text
    assert "Thanks for your enquiry" in response.json()["message"]

    login_as(client, "admin@example.test", "Admin-password-123")
    leads = client.get("/api/leads?q=new.student@example.com").json()["items"]
    assert len(leads) == 1
    lead = leads[0]
    assert lead["contact_name"] == payload["contact_name"]
    assert lead["email"] == payload["email"]
    assert lead["company"] == payload["organization"]
    assert lead["source"] == "Website enquiry form"
    assert lead["status"] == "NEW"
    assert lead["assigned_to_id"] is None
    assert "Program of interest: Computer Science" in lead["description"]
    assert client.get(f"/api/leads/{lead['id']}/history").json()["statuses"][0]["new_status"] == "NEW"

    for index in range(4):
        limited_response = client.post(
            "/api/public/enquiries",
            json={**payload, "email": f"student{index}@example.com"},
        )
        assert limited_response.status_code == 201
    blocked = client.post(
        "/api/public/enquiries",
        json={**payload, "email": "sixth.student@example.com"},
    )
    assert blocked.status_code == 429


def test_public_enquiry_requires_active_admin(client, application_bundle):
    _application, factory = application_bundle
    with factory() as db:
        db.query(User).filter(User.role == "admin").delete()
        db.commit()
    response = client.post(
        "/api/public/enquiries",
        json={"contact_name": "New Student", "email": "student@example.com"},
    )
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


def test_student_email_verification_and_private_enquiry_tracking(
    client, users, application_bundle, csrf_headers, monkeypatch
):
    sent = {}

    def capture_verification_email(email, full_name, url):
        sent.update(email=email, full_name=full_name, url=url)

    monkeypatch.setattr(settings, "public_base_url", "http://testserver")
    monkeypatch.setattr(settings, "smtp_host", "smtp.example.com")
    monkeypatch.setattr(settings, "smtp_from_email", "admissions@example.com")
    monkeypatch.setattr(
        "app.routers.students.send_verification_email",
        capture_verification_email,
    )

    client.get("/api/auth/csrf")
    payload = {
        "email": "student@example.com",
        "full_name": "Test Student",
        "password": "Student-password-123",
    }
    registration = client.post(
        "/api/student/auth/register",
        json=payload,
        headers=csrf_headers(client),
    )
    assert registration.status_code == 202
    assert sent["email"] == payload["email"]
    token = parse_qs(urlparse(sent["url"]).query)["token"][0]

    unverified_login = client.post(
        "/api/student/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
        headers=csrf_headers(client),
    )
    assert unverified_login.status_code == 403
    assert client.get("/api/student/enquiries").status_code == 401

    verified = client.get("/api/student/auth/verify", params={"token": token})
    assert verified.status_code == 200
    assert client.get("/api/student/auth/verify", params={"token": token}).status_code == 400

    _application, factory = application_bundle
    with factory() as db:
        db.add_all(
            [
                Lead(
                    contact_name="Website Enquiry",
                    email=payload["email"],
                    source="Website enquiry form",
                    description="Program of interest: Biology",
                    created_by_id=users["admin"],
                ),
                Lead(
                    contact_name="Internal CRM Lead",
                    email=payload["email"],
                    source="Referral",
                    created_by_id=users["admin"],
                ),
            ]
        )
        db.commit()

    login = client.post(
        "/api/student/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
        headers=csrf_headers(client),
    )
    assert login.status_code == 200, login.text
    assert login.json()["email"] == payload["email"]
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/leads").status_code == 401

    tracked = client.get("/api/student/enquiries")
    assert tracked.status_code == 200
    assert len(tracked.json()) == 1
    assert tracked.json()[0]["contact_name"] == "Website Enquiry"
    assert client.post(
        "/api/student/auth/logout",
        headers=csrf_headers(client),
    ).status_code == 204
    assert client.get("/api/student/enquiries").status_code == 401


def test_student_registration_requires_mail_configuration(
    client, application_bundle, csrf_headers, monkeypatch
):
    monkeypatch.setattr(settings, "public_base_url", "")
    monkeypatch.setattr(settings, "smtp_host", "")
    monkeypatch.setattr(settings, "smtp_from_email", "")
    client.get("/api/auth/csrf")
    response = client.post(
        "/api/student/auth/register",
        json={
            "email": "student@example.com",
            "full_name": "Test Student",
            "password": "Student-password-123",
        },
        headers=csrf_headers(client),
    )
    assert response.status_code == 503
    _application, factory = application_bundle
    with factory() as db:
        assert db.query(StudentAccount).count() == 0


def test_cookie_authentication_csrf_and_employee_permissions(client, users, login_as, csrf_headers):
    assert client.get("/").status_code == 200
    assert '<div id="root"></div>' in client.get("/").text
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/auth/me").status_code == 401

    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    denied = client.post(
        "/api/auth/login",
        json={"email": "admin@example.test", "password": "Admin-password-123"},
    )
    assert denied.status_code == 403
    response = client.post(
        "/api/auth/login",
        json={"email": "admin@example.test", "password": "wrong-password"},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 401

    login_as(client, "employee@example.test", "Employee-password-123")
    assert client.get("/api/auth/me").json()["role"] == "employee"
    employee_page = client.get("/employees")
    assert employee_page.status_code == 200
    assert '<div id="root"></div>' in employee_page.text
    assert client.get("/api/employees").status_code == 403
    assert client.post(
        "/api/employees",
        json={
            "email": "blocked@example.test",
            "full_name": "Not Allowed",
            "password": "Secure-password-123",
        },
        headers=csrf_headers(client),
    ).status_code == 403
    assert client.post(
        "/api/leads",
        json={"contact_name": "No CSRF"},
    ).status_code == 403
    assert "HttpOnly" in client.cookies.jar._cookies["testserver.local"]["/"]["minicrm_session"]._rest
    assert client.post("/api/auth/logout", headers=csrf_headers(client)).status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_lead_crud_search_pipeline_history_assignment_and_scoping(
    client, users, login_as, csrf_headers
):
    login_as(client, "admin@example.test", "Admin-password-123")
    employee_id = users["employee"]
    headers = csrf_headers(client)
    first = client.post(
        "/api/leads",
        json={
            "contact_name": "Avery Customer",
            "company": "Acme",
            "email": "avery@acme.test",
            "value": "125.50",
        },
        headers=headers,
    )
    assert first.status_code == 201, first.text
    first_id = first.json()["id"]
    second = client.post(
        "/api/leads",
        json={
            "contact_name": "Morgan Client",
            "company": "Northwind",
            "assigned_to_id": employee_id,
            "value": 500,
        },
        headers=headers,
    )
    assert second.status_code == 201
    second_id = second.json()["id"]
    third = client.post(
        "/api/leads",
        json={"contact_name": "Unassigned Prospect", "company": "Elsewhere"},
        headers=headers,
    )
    assert third.status_code == 201
    disposable = client.post(
        "/api/leads",
        json={"contact_name": "Disposable Record"},
        headers=headers,
    )
    assert disposable.status_code == 201
    assert client.delete(
        f"/api/leads/{disposable.json()['id']}",
        headers=headers,
    ).status_code == 204
    assert client.get(f"/api/leads/{disposable.json()['id']}").status_code == 404

    filtered = client.get("/api/leads?q=ACME&page=1&page_size=1")
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == first_id
    paged = client.get("/api/leads?page=1&page_size=2").json()
    assert paged["total"] == 3 and paged["pages"] == 2 and len(paged["items"]) == 2

    updated = client.patch(
        f"/api/leads/{first_id}",
        json={"phone": "555-0123"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["phone"] == "555-0123"
    assert client.post(
        f"/api/leads/{first_id}/status",
        json={"status": "CONTACTED", "note": "Spoke today"},
        headers=headers,
    ).json()["status"] == "CONTACTED"
    invalid_transition = client.post(
        f"/api/leads/{first_id}/status",
        json={"status": "CONVERTED"},
        headers=headers,
    )
    assert invalid_transition.status_code == 409
    history = client.get(f"/api/leads/{first_id}/history").json()
    assert [entry["new_status"] for entry in history["statuses"]] == ["NEW", "CONTACTED"]

    assert client.post(
        f"/api/leads/{third.json()['id']}/assign",
        json={"assigned_to_id": employee_id, "note": "Even workload"},
        headers=headers,
    ).status_code == 200
    assignment_history = client.get(f"/api/leads/{third.json()['id']}/history").json()
    assert assignment_history["assignments"][-1]["new_assignee_id"] == employee_id

    assert client.post(
        f"/api/leads/{second_id}/interactions",
        json={"kind": "CALL", "body": "Discussed next steps"},
        headers=headers,
    ).status_code == 201
    assert len(client.get(f"/api/leads/{second_id}/interactions").json()) == 1

    client.post("/api/auth/logout", headers=headers)
    login_as(client, "employee@example.test", "Employee-password-123")
    own = client.get("/api/leads")
    assert own.status_code == 200
    assert {item["id"] for item in own.json()["items"]} == {second_id, third.json()["id"]}
    assert client.get(f"/api/leads/{first_id}").status_code == 404
    assert client.delete(
        f"/api/leads/{second_id}",
        headers=csrf_headers(client),
    ).status_code == 403


def test_csv_import_skips_existing_and_repeated_emails_and_reports_invalid_rows(
    client, users, login_as, csrf_headers
):
    login_as(client, "admin@example.test", "Admin-password-123")
    headers = csrf_headers(client)
    existing = client.post(
        "/api/leads",
        json={"contact_name": "Already Here", "email": "existing@example.test"},
        headers=headers,
    )
    assert existing.status_code == 201
    csv_contents = (
        "Contact Name,Company,Email,Phone,Source,Notes,Value\n"
        "Existing Copy,Acme,EXISTING@example.test,,Import,,100\n"
        "New Student,School,new@example.test,555-0101,Website,Asked for details,250\n"
        "Repeated Student,Other,new@example.test,,Referral,,0\n"
        ",Missing Name,,555-0102,Website,,0\n"
        "Bad Email,Other,not-an-email,,Website,,0\n"
        "No Email,Somewhere,,,Website,,0\n"
    )
    response = client.post(
        "/api/leads/import",
        files={"file": ("sample.csv", csv_contents.encode("utf-8"), "text/csv")},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert (result["created"], result["duplicates"], result["invalid"]) == (2, 2, 2), result
    assert [item["status"] for item in result["results"]] == [
        "duplicate",
        "created",
        "duplicate",
        "invalid",
        "invalid",
        "created",
    ]
    imported_ids = [
        item["lead_id"] for item in result["results"] if item["status"] == "created"
    ]
    page = client.get("/api/leads?page=1&page_size=100").json()
    imported = [lead for lead in page["items"] if lead["id"] in imported_ids]
    assert len(imported) == 2
    assert all(lead["status"] == "NEW" and lead["assigned_to_id"] is None for lead in imported)
    for lead_id in imported_ids:
        history = client.get(f"/api/leads/{lead_id}/history").json()
        assert [item["new_status"] for item in history["statuses"]] == ["NEW"]


def test_employee_csv_import_assigns_leads_to_self_and_rejects_non_csv(
    client, users, login_as, csrf_headers
):
    login_as(client, "employee@example.test", "Employee-password-123")
    headers = csrf_headers(client)
    response = client.post(
        "/api/leads/import",
        files={
            "file": (
                "employee.csv",
                b"contact_name,email\nOwn Lead,own@example.test\n",
                "text/csv",
            )
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text
    lead_id = next(
        item["lead_id"]
        for item in response.json()["results"]
        if item["status"] == "created"
    )
    assert client.get(f"/api/leads/{lead_id}").json()["assigned_to_id"] == users["employee"]
    assert client.get("/api/leads?page=1&page_size=100").json()["total"] == 1
    assert client.post(
        "/api/leads/import",
        files={"file": ("leads.txt", b"contact_name\nA Name\n", "text/plain")},
        headers=headers,
    ).status_code == 400


def test_csv_import_enforces_upload_and_row_limits(client, users, login_as, csrf_headers):
    login_as(client, "admin@example.test", "Admin-password-123")
    headers = csrf_headers(client)
    too_many_rows = "contact_name\n" + "".join(f"Student {index}\n" for index in range(501))
    row_limit = client.post(
        "/api/leads/import",
        files={"file": ("large.csv", too_many_rows.encode(), "text/csv")},
        headers=headers,
    )
    assert row_limit.status_code == 413

    too_large = b"contact_name\n" + b"x" * (2 * 1024 * 1024)
    size_limit = client.post(
        "/api/leads/import",
        files={"file": ("large.csv", too_large, "text/csv")},
        headers=headers,
    )
    assert size_limit.status_code == 413


def test_followup_lifecycle_scoping_and_analytics(client, users, login_as, csrf_headers):
    login_as(client, "admin@example.test", "Admin-password-123")
    headers = csrf_headers(client)
    lead = client.post(
        "/api/leads",
        json={
            "contact_name": "Follow-up Lead",
            "assigned_to_id": users["employee"],
            "value": 250,
        },
        headers=headers,
    ).json()
    now = datetime.now(timezone.utc)
    past = client.post(
        "/api/followups",
        json={
            "lead_id": lead["id"],
            "due_at": (now - timedelta(days=1)).isoformat(),
            "note": "Past call",
            "assigned_to_id": users["employee"],
        },
        headers=headers,
    )
    upcoming = client.post(
        "/api/followups",
        json={
            "lead_id": lead["id"],
            "due_at": (now + timedelta(days=2)).isoformat(),
            "note": "Upcoming demo",
            "assigned_to_id": users["employee"],
        },
        headers=headers,
    )
    assert past.status_code == upcoming.status_code == 201
    past_id, upcoming_id = past.json()["id"], upcoming.json()["id"]
    assert past.json()["due_at"].endswith(("Z", "+00:00"))
    assert client.patch(
        f"/api/followups/{upcoming_id}",
        json={"note": "Updated demo reminder"},
        headers=headers,
    ).json()["note"] == "Updated demo reminder"
    disposable = client.post(
        "/api/followups",
        json={
            "lead_id": lead["id"],
            "due_at": (now + timedelta(days=3)).isoformat(),
            "note": "Delete this reminder",
        },
        headers=headers,
    ).json()
    assert client.delete(
        f"/api/followups/{disposable['id']}",
        headers=headers,
    ).status_code == 204
    assert client.get(f"/api/followups/{disposable['id']}").status_code == 404
    assert len(client.get("/api/followups/overdue").json()) == 1
    assert len(client.get("/api/followups/upcoming").json()) == 1
    summary = client.get("/api/analytics/summary").json()
    assert summary["total_leads"] == 1
    assert summary["open_leads"] == 1
    assert summary["pipeline_value"] == "250.00"
    assert summary["overdue_followups"] == 1
    assert summary["upcoming_followups"] == 1

    client.post("/api/auth/logout", headers=headers)
    login_as(client, "employee@example.test", "Employee-password-123")
    assert len(client.get("/api/followups").json()) == 2
    assert client.post(
        f"/api/followups/{past_id}/complete",
        headers=csrf_headers(client),
    ).json()["status"] == "COMPLETED"
    assert client.post(
        f"/api/followups/{upcoming_id}/cancel",
        headers=csrf_headers(client),
    ).json()["status"] == "CANCELLED"
    assert client.get("/api/followups/overdue").json() == []
    assert client.post(
        f"/api/followups/{past_id}/complete",
        headers=csrf_headers(client),
    ).status_code == 409
    employee_summary = client.get("/api/analytics/summary").json()
    assert employee_summary["total_leads"] == 1
    assert employee_summary["won_leads"] == 0
    assert employee_summary["overdue_followups"] == 0


def test_employee_cannot_assign_or_access_another_employees_lead(
    client, users, login_as, csrf_headers
):
    login_as(client, "admin@example.test", "Admin-password-123")
    response = client.post(
        "/api/leads",
        json={
            "contact_name": "Private Record",
            "assigned_to_id": users["other"],
        },
        headers=csrf_headers(client),
    )
    lead_id = response.json()["id"]
    client.post("/api/auth/logout", headers=csrf_headers(client))
    login_as(client, "employee@example.test", "Employee-password-123")
    assert client.get(f"/api/leads/{lead_id}").status_code == 404
    assert client.post(
        f"/api/leads/{lead_id}/assign",
        json={"assigned_to_id": users["employee"]},
        headers=csrf_headers(client),
    ).status_code == 403


def test_admin_crud_employee_and_react_routes(client, users, login_as, csrf_headers):
    login_as(client, "admin@example.test", "Admin-password-123")
    for path in ("/login", "/dashboard", "/leads", "/kanban", "/followups", "/employees", "/enquiry"):
        response = client.get(path)
        assert response.status_code == 200
        assert '<div id="root"></div>' in response.text

    headers = csrf_headers(client)
    employee = client.post(
        "/api/employees",
        json={
            "email": "new.person@example.test",
            "full_name": "New Person",
            "password": "Strong-password-123",
        },
        headers=headers,
    )
    assert employee.status_code == 201
    assert employee.json()["role"] == "employee"
    assert client.patch(
        f"/api/employees/{employee.json()['id']}/active?active=false",
        headers=csrf_headers(client),
    ).json()["is_active"] is False
    assert client.post(
        "/api/auth/login",
        json={"email": "new.person@example.test", "password": "Strong-password-123"},
        headers=csrf_headers(client),
    ).status_code == 401

    lead = client.post(
        "/api/leads",
        json={"contact_name": "Rendered Detail", "company": "CRM"},
        headers=csrf_headers(client),
    )
    assert lead.status_code == 201
    assert client.get(f"/leads/{lead.json()['id']}").status_code == 200
    assert client.post(
        f"/api/leads/{lead.json()['id']}/interactions",
        json={"kind": "CALL", "body": "A first note"},
        headers=csrf_headers(client),
    ).status_code == 201
    interaction_history = client.get(
        f"/api/leads/{lead.json()['id']}/interactions"
    ).json()
    assert interaction_history[0]["body"] == "A first note"
    assert client.post(
        "/api/auth/logout",
        headers=csrf_headers(client),
    ).status_code == 204


def test_employee_read_update_and_soft_delete(client, users, login_as, csrf_headers):
    login_as(client, "admin@example.test", "Admin-password-123")
    employee_id = users["employee"]
    assert client.get(f"/api/employees/{employee_id}").status_code == 200

    updated = client.patch(
        f"/api/employees/{employee_id}",
        json={
            "full_name": "  Updated Employee  ",
            "email": "updated@example.test",
            "password": "Replacement-password-123",
        },
        headers=csrf_headers(client),
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Updated Employee"
    assert updated.json()["email"] == "updated@example.test"
    assert client.patch(
        f"/api/employees/{employee_id}",
        json={"email": "other@example.test"},
        headers=csrf_headers(client),
    ).status_code == 409

    assert client.delete(
        f"/api/employees/{employee_id}",
        headers=csrf_headers(client),
    ).status_code == 204
    assert client.get(f"/api/employees/{employee_id}").json()["is_active"] is False
    assert client.post(
        "/api/auth/login",
        json={"email": "updated@example.test", "password": "Replacement-password-123"},
        headers=csrf_headers(client),
    ).status_code == 401

    assert client.patch(
        f"/api/employees/{employee_id}/active?active=true",
        headers=csrf_headers(client),
    ).status_code == 200
    client.post("/api/auth/logout", headers=csrf_headers(client))
    login_as(client, "updated@example.test", "Replacement-password-123")
    assert client.get("/api/auth/me").json()["id"] == employee_id


def test_login_rejects_bcrypt_passwords_longer_than_72_bytes(
    client, users, application_bundle
):
    _application, factory = application_bundle
    with factory() as db:
        db.add(
            User(
                email="bcrypt-limit@example.test",
                full_name="Bcrypt Limit",
                role="employee",
                password_hash=hash_password("x" * 72),
            )
        )
        db.commit()
    csrf = client.get("/api/auth/csrf").json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        json={"email": "bcrypt-limit@example.test", "password": "x" * 72 + "different"},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 401


def test_employee_analytics_is_admin_only(client, users, login_as, csrf_headers):
    login_as(client, "employee@example.test", "Employee-password-123")
    assert client.get("/api/analytics/employees").status_code == 403

    client.post("/api/auth/logout", headers=csrf_headers(client))
    login_as(client, "admin@example.test", "Admin-password-123")
    stats = client.get("/api/analytics/employees").json()
    assert any(item["employee_id"] == users["employee"] for item in stats)
    assert all(item["total_leads"] >= 0 for item in stats)


def test_dashboard_analytics_returns_frontend_fields_and_respects_employee_scope(
    client, users, login_as, csrf_headers
):
    login_as(client, "admin@example.test", "Admin-password-123")
    lead = client.post(
        "/api/leads",
        json={
            "contact_name": "Dashboard Prospect",
            "email": "prospect@example.test",
            "assigned_to_id": users["employee"],
        },
        headers=csrf_headers(client),
    )
    assert lead.status_code == 201
    lead_id = lead.json()["id"]
    interaction = client.post(
        f"/api/leads/{lead_id}/interactions",
        json={"kind": "CALL", "body": "Discussed admissions"},
        headers=csrf_headers(client),
    )
    assert interaction.status_code == 201

    dashboard = client.get("/api/analytics/dashboard")
    assert dashboard.status_code == 200, dashboard.text
    payload = dashboard.json()
    assert len(payload["weekly_activity"]) == 7
    employee = next(
        item for item in payload["employees"]
        if item["employee_id"] == users["employee"]
    )
    assert employee["email"] == "employee@example.test"
    assert payload["recent_leads"][0]["id"] == lead_id
    assert payload["activity_counts"]["CALL"] == 1

    client.post("/api/auth/logout", headers=csrf_headers(client))
    login_as(client, "employee@example.test", "Employee-password-123")
    employee_dashboard = client.get("/api/analytics/dashboard")
    assert employee_dashboard.status_code == 200
    employee_payload = employee_dashboard.json()
    assert employee_payload["employees"] == []
    assert employee_payload["summary"]["total_leads"] == 1
    assert employee_payload["activity_counts"]["CALL"] == 1


def test_lead_api_supports_pagination_for_react_frontend(client, users, login_as):
    login_as(client, "admin@example.test", "Admin-password-123")
    headers = {"X-CSRF-Token": client.cookies.get("minicrm_csrf")}
    for name in ("Page One", "Page Two", "Page Three"):
        response = client.post(
            "/api/leads",
            json={"contact_name": name},
            headers=headers,
        )
        assert response.status_code == 201

    page = client.get("/api/leads?page=2&page_size=1")
    assert page.status_code == 200
    assert page.json()["total"] == 3
    assert len(page.json()["items"]) == 1
