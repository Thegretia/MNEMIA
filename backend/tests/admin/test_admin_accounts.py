from sqlalchemy import select

from backend.db.models.audit import AuditLog
from backend.db.models.identity import User
from backend.domain.enums import AccountStatus
from backend.tests.admin.helpers import (
    create_user,
    login,
    login_super_admin,
    seed_super_admin,
)


STAFF_PAYLOAD = {
    "full_name": "  Mireille   Ekambi ",
    "email": "Secretariat@Example.org",
    "password": "Secretariat2026",
    "grade": "Secrétaire",
}


def test_student_cannot_reach_account_administration(client, session):
    seed_super_admin(session)
    create_user(session, "etudiant@example.org", "student")
    headers = login(client, "etudiant@example.org")

    assert client.get("/api/v1/admin/users").status_code == 403
    response = client.post("/api/v1/admin/users/staff", json=STAFF_PAYLOAD, headers=headers)
    assert response.status_code == 403


def test_admin_staff_cannot_manage_accounts(client, session):
    seed_super_admin(session)
    create_user(session, "staff@example.org", "admin_staff")
    login(client, "staff@example.org")
    assert client.get("/api/v1/admin/users").status_code == 403


def test_create_staff_account_then_staff_can_log_in(client, session):
    admin = seed_super_admin(session)
    headers = login_super_admin(client)

    response = client.post("/api/v1/admin/users/staff", json=STAFF_PAYLOAD, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "secretariat@example.org"
    assert body["full_name"] == "Mireille Ekambi"
    assert body["account_status"] == "active"
    assert body["roles"] == ["admin_staff"]
    assert body["role_assignments"][0]["granted_by_id"] == str(admin.id)

    duplicate = client.post("/api/v1/admin/users/staff", json=STAFF_PAYLOAD, headers=headers)
    assert duplicate.status_code == 409

    entry = session.scalar(select(AuditLog).where(AuditLog.action == "account.staff_created"))
    assert entry is not None and entry.actor_id == admin.id
    assert "password" not in str(entry.details).casefold()

    client.post("/api/v1/auth/logout", headers=headers)
    login(client, "secretariat@example.org", "Secretariat2026")


def test_create_staff_rejects_weak_password_and_missing_staff_role(client, session):
    seed_super_admin(session)
    headers = login_super_admin(client)

    weak = client.post(
        "/api/v1/admin/users/staff",
        json={**STAFF_PAYLOAD, "password": "courtcourt"},
        headers=headers,
    )
    assert weak.status_code == 422
    teacher_only = client.post(
        "/api/v1/admin/users/staff",
        json={**STAFF_PAYLOAD, "roles": ["teacher"]},
        headers=headers,
    )
    assert teacher_only.status_code == 422


def test_administrator_cannot_create_a_super_admin(client, session):
    seed_super_admin(session)
    create_user(session, "admin@example.org", "administrator")
    headers = login(client, "admin@example.org")

    response = client.post(
        "/api/v1/admin/users/staff",
        json={**STAFF_PAYLOAD, "roles": ["super_admin"]},
        headers=headers,
    )
    assert response.status_code == 403
    allowed = client.post(
        "/api/v1/admin/users/staff",
        json={**STAFF_PAYLOAD, "roles": ["admin_staff", "teacher"]},
        headers=headers,
    )
    assert allowed.status_code == 201
    assert allowed.json()["roles"] == ["admin_staff", "teacher"]


def test_validate_pending_account_requires_confirmed_email(client, session):
    seed_super_admin(session)
    pending = create_user(
        session, "nouveau@example.org", "student", status=AccountStatus.PENDING, verified=False
    )
    headers = login_super_admin(client)

    refused = client.post(f"/api/v1/admin/users/{pending.id}/validate", headers=headers)
    assert refused.status_code == 409
    forced = client.post(
        f"/api/v1/admin/users/{pending.id}/validate?force=true",
        json={"reason": "Inscription vérifiée au secrétariat"},
        headers=headers,
    )
    assert forced.status_code == 200, forced.text
    assert forced.json()["account_status"] == "active"
    again = client.post(f"/api/v1/admin/users/{pending.id}/validate", headers=headers)
    assert again.status_code == 409


def test_deactivate_revokes_sessions_and_reactivate_restores_access(client, session, engine):
    seed_super_admin(session)
    teacher = create_user(session, "prof@example.org", "teacher")
    headers = login_super_admin(client)

    response = client.post(
        f"/api/v1/admin/users/{teacher.id}/deactivate",
        json={"reason": "Départ"},
        headers=headers,
    )
    assert response.status_code == 200
    assert response.json()["account_status"] == "disabled"
    session.expire_all()
    assert session.get(User, teacher.id).token_version == 1

    assert client.post(f"/api/v1/admin/users/{teacher.id}/deactivate", headers=headers).status_code == 409
    reactivated = client.post(f"/api/v1/admin/users/{teacher.id}/reactivate", headers=headers)
    assert reactivated.status_code == 200
    assert reactivated.json()["account_status"] == "active"


def test_admin_cannot_deactivate_self_or_super_admin(client, session):
    root = seed_super_admin(session)
    admin = create_user(session, "admin@example.org", "administrator")
    headers = login(client, "admin@example.org")

    assert client.post(f"/api/v1/admin/users/{admin.id}/deactivate", headers=headers).status_code == 409
    assert client.post(f"/api/v1/admin/users/{root.id}/deactivate", headers=headers).status_code == 403


def test_write_routes_require_csrf(client, session):
    seed_super_admin(session)
    teacher = create_user(session, "prof@example.org", "teacher")
    login_super_admin(client)
    assert client.post(f"/api/v1/admin/users/{teacher.id}/deactivate").status_code == 403


def test_list_and_filter_users(client, session):
    seed_super_admin(session)
    create_user(session, "awa@example.org", "student", status=AccountStatus.PENDING)
    create_user(session, "paul@example.org", "teacher")
    login_super_admin(client)

    pending = client.get("/api/v1/admin/users", params={"status": "pending"})
    assert pending.status_code == 200
    assert [item["email"] for item in pending.json()["items"]] == ["awa@example.org"]

    teachers = client.get("/api/v1/admin/users", params={"role": "teacher"})
    assert teachers.json()["total"] == 1
    search = client.get("/api/v1/admin/users", params={"q": "PAUL", "page_size": 1})
    assert search.json()["items"][0]["email"] == "paul@example.org"
    assert client.get("/api/v1/admin/users", params={"status": "inconnu"}).status_code == 422


def test_delete_account_and_unknown_account(client, session):
    seed_super_admin(session)
    student = create_user(session, "awa@example.org", "student")
    headers = login_super_admin(client)

    assert client.request("DELETE", f"/api/v1/admin/users/{student.id}", headers=headers).status_code == 204
    assert client.get(f"/api/v1/admin/users/{student.id}").status_code == 404
    entry = session.scalar(select(AuditLog).where(AuditLog.action == "account.deleted"))
    assert entry.details["email"] == "awa@example.org"


def test_delete_account_with_notifications(client, session):
    from backend.db.models.audit import Notification

    seed_super_admin(session)
    student = create_user(session, "awa@example.org", "student")
    session.add(Notification(user_id=student.id, kind="account_validated", message="Bienvenue"))
    session.commit()
    headers = login_super_admin(client)

    response = client.request("DELETE", f"/api/v1/admin/users/{student.id}", headers=headers)
    assert response.status_code == 204
    session.expire_all()
    assert session.scalar(select(Notification)) is None


def test_user_search_treats_wildcards_literally(client, session):
    seed_super_admin(session)
    create_user(session, "awa@example.org", "student")
    login_super_admin(client)

    assert client.get("/api/v1/admin/users", params={"q": "%"}).json()["total"] == 0
    assert client.get("/api/v1/admin/users", params={"q": "AWA@"}).json()["total"] == 1
