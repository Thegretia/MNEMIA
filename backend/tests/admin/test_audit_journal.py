from datetime import UTC, datetime, timedelta

from backend.services.audit import record_audit
from backend.tests.admin.helpers import (
    create_user,
    login,
    login_super_admin,
    seed_super_admin,
)


def test_journal_lists_sensitive_actions_with_actor(client, session):
    root = seed_super_admin(session)
    teacher = create_user(session, "prof@example.org", "teacher")
    headers = login_super_admin(client)
    client.post(f"/api/v1/admin/users/{teacher.id}/deactivate", json={"reason": "Départ"}, headers=headers)
    client.post(f"/api/v1/admin/users/{teacher.id}/reactivate", headers=headers)
    client.post("/api/v1/references/years", json={"year": 2026}, headers=headers)

    response = client.get("/api/v1/admin/audit-logs")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == 3
    assert {item["action"] for item in body["items"]} == {
        "account.deactivated",
        "account.reactivated",
        "reference.year_created",
    }
    deactivated = next(item for item in body["items"] if item["action"] == "account.deactivated")
    assert deactivated["actor_email"] == "root@mnemia.org"
    assert deactivated["actor_id"] == str(root.id)
    assert deactivated["target_id"] == str(teacher.id)
    assert deactivated["details"]["reason"] == "Départ"

    prefix = client.get("/api/v1/admin/audit-logs", params={"action": "account."}).json()
    assert prefix["total"] == 2
    exact = client.get("/api/v1/admin/audit-logs", params={"action": "account.reactivated"}).json()
    assert exact["total"] == 1
    by_target = client.get(
        "/api/v1/admin/audit-logs", params={"target_type": "user", "target_id": str(teacher.id)}
    ).json()
    assert by_target["total"] == 2
    paged = client.get("/api/v1/admin/audit-logs", params={"page_size": 1, "page": 2}).json()
    assert len(paged["items"]) == 1 and paged["total"] == 3

    actions = client.get("/api/v1/admin/audit-logs/actions").json()
    assert actions == ["account.deactivated", "account.reactivated", "reference.year_created"]


def test_journal_date_and_outcome_filters(client, session):
    seed_super_admin(session)
    record_audit(session, action="auth.login_failed", outcome="failure", target_type="user")
    session.commit()
    login_super_admin(client)

    failures = client.get("/api/v1/admin/audit-logs", params={"outcome": "failure"}).json()
    assert failures["total"] == 1 and failures["items"][0]["actor_id"] is None
    future = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    assert client.get("/api/v1/admin/audit-logs", params={"date_from": future}).json()["total"] == 0
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    assert client.get(
        "/api/v1/admin/audit-logs", params={"date_from": future, "date_to": past}
    ).status_code == 422


def test_journal_is_reserved_to_administrators(client, session):
    seed_super_admin(session)
    create_user(session, "staff@example.org", "admin_staff")
    login(client, "staff@example.org")
    assert client.get("/api/v1/admin/audit-logs").status_code == 403
