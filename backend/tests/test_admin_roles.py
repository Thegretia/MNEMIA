from sqlalchemy import select

from backend.db.models.audit import AuditLog
from backend.tests.admin_helpers import (
    create_user,
    login,
    login_super_admin,
    seed_super_admin,
)


def test_grant_role_gives_inherited_rights(client, session):
    seed_super_admin(session)
    teacher = create_user(session, "chef@example.org", "teacher")
    headers = login_super_admin(client)

    response = client.post(
        f"/api/v1/admin/users/{teacher.id}/roles",
        json={"role_code": "administrator"},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["roles"] == ["administrator", "teacher"]
    assert set(body["effective_roles"]) == {"administrator", "admin_staff", "teacher"}

    duplicate = client.post(
        f"/api/v1/admin/users/{teacher.id}/roles",
        json={"role_code": "administrator"},
        headers=headers,
    )
    assert duplicate.status_code == 409
    assert session.scalar(select(AuditLog).where(AuditLog.action == "role.granted"))


def test_revoke_role_keeps_history_and_cuts_access(client, session):
    seed_super_admin(session)
    staff = create_user(session, "staff@example.org", "teacher", "administrator")
    headers = login_super_admin(client)

    response = client.request(
        "DELETE", f"/api/v1/admin/users/{staff.id}/roles/administrator", headers=headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["roles"] == ["teacher"]
    revoked = [item for item in body["role_assignments"] if item["code"] == "administrator"]
    assert revoked[0]["is_active"] is False

    client.post("/api/v1/auth/logout", headers=headers)
    login(client, "staff@example.org")
    assert client.get("/api/v1/admin/users").status_code == 403

    # Une nouvelle attribution réactive l’ancienne ligne.
    login_super_admin(client)
    headers = {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}
    again = client.post(
        f"/api/v1/admin/users/{staff.id}/roles",
        json={"role_code": "administrator"},
        headers=headers,
    )
    assert again.status_code == 200
    assert again.json()["roles"] == ["administrator", "teacher"]


def test_role_guards(client, session):
    root = seed_super_admin(session)
    admin = create_user(session, "admin@example.org", "administrator")
    student = create_user(session, "awa@example.org", "student")
    headers = login(client, "admin@example.org")

    def grant(user, code):
        return client.post(
            f"/api/v1/admin/users/{user.id}/roles", json={"role_code": code}, headers=headers
        )

    def revoke(user, code):
        return client.request(
            "DELETE", f"/api/v1/admin/users/{user.id}/roles/{code}", headers=headers
        )

    assert grant(student, "super_admin").status_code == 403  # élévation interdite
    assert grant(root, "teacher").status_code == 403  # compte super admin protégé
    assert revoke(admin, "administrator").status_code == 409  # ses propres droits
    assert revoke(student, "student").status_code == 409  # dernier rôle
    assert revoke(student, "teacher").status_code == 404  # rôle non attribué
    assert grant(student, "inconnu").status_code == 422
    assert grant(student, "teacher").status_code == 200


def test_last_super_admin_cannot_lose_the_role(client, session):
    root = seed_super_admin(session)
    other = create_user(session, "root2@example.org", "super_admin", "teacher")
    headers = login_super_admin(client)

    first = client.request(
        "DELETE", f"/api/v1/admin/users/{other.id}/roles/super_admin", headers=headers
    )
    assert first.status_code == 200
    second = client.post(f"/api/v1/admin/users/{other.id}/roles", json={"role_code": "administrator"}, headers=headers)
    assert second.status_code == 200
    # root est désormais le seul super administrateur actif : un autre super admin
    # ne pourrait pas le lui retirer, et il ne peut pas se le retirer lui-même.
    own = client.request(
        "DELETE", f"/api/v1/admin/users/{root.id}/roles/super_admin", headers=headers
    )
    assert own.status_code == 409
