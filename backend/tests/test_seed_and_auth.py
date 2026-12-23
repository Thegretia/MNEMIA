from sqlalchemy import func, select

from backend.core.config import Settings
from backend.core.security import verify_password
from backend.db.models.identity import Role, User, UserRole
from backend.db.seed import seed_initial_data


ADMIN_EMAIL = "admin@mnemia.org"
ADMIN_PASSWORD = "MNEMIA-test-super-admin-2026!"


def test_database_url_escapes_reserved_password_characters():
    settings = Settings(
        database_host="db",
        database_password="pass@word/with:reserved%chars",
    )

    assert settings.sqlalchemy_database_url == (
        "postgresql+psycopg://mnemia:pass%40word%2Fwith%3Areserved%25chars@db:5432/mnemia"
    )


def seed_admin(session):
    return seed_initial_data(
        session,
        email=ADMIN_EMAIL,
        password=ADMIN_PASSWORD,
        full_name="MNEMIA Test Super Admin",
    )


def test_seed_creates_roles_and_super_admin_once(session):
    first = seed_admin(session)
    session.commit()
    second = seed_admin(session)
    session.commit()

    user = session.scalar(select(User).where(User.email == ADMIN_EMAIL))
    assert first.created is True
    assert first.roles_created == 5
    assert second.created is False
    assert second.roles_created == 0
    assert session.scalar(select(func.count()).select_from(User)) == 1
    assert session.scalar(select(func.count()).select_from(Role)) == 5
    assert verify_password(ADMIN_PASSWORD, user.password_hash)
    assert session.get(UserRole, (user.id, session.scalar(select(Role.id).where(Role.code == "super_admin"))))


def test_seed_refuses_a_weak_or_placeholder_password(session):
    try:
        seed_initial_data(
            session,
            email=ADMIN_EMAIL,
            password="CHANGE_ME_bad",
            full_name="Admin",
        )
    except ValueError as exc:
        assert "au moins 16 caractères" in str(exc)
    else:
        raise AssertionError("Le seeder doit refuser un mot de passe de démonstration.")


def test_super_admin_can_log_in_and_test_routes_in_swagger(client, session):
    seed_admin(session)
    session.commit()

    response = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert response.status_code == 200, response.text
    assert response.json()["email"] == ADMIN_EMAIL
    assert {"admin_staff", "administrator", "super_admin"}.issubset(
        set(response.json()["roles"])
    )
    assert "httponly" in response.headers["set-cookie"].casefold()

    current_user = client.get("/api/v1/auth/me")
    assert current_user.status_code == 200
    assert current_user.json()["full_name"] == "MNEMIA Test Super Admin"

    roles = client.get("/api/v1/admin/roles")
    assert roles.status_code == 200
    assert {role["code"] for role in roles.json()} == {
        "student",
        "teacher",
        "admin_staff",
        "administrator",
        "super_admin",
    }
    docs = client.get("/docs")
    assert docs.status_code == 200
    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    assert "MNEMIA access cookie" in openapi.json()["components"]["securitySchemes"]


def test_logout_requires_csrf_and_revokes_the_session(client, session):
    seed_admin(session)
    session.commit()
    client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )

    missing_csrf = client.post("/api/v1/auth/logout")
    assert missing_csrf.status_code == 403

    csrf_token = client.cookies.get("mnemia_csrf")
    logged_out = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": csrf_token},
    )
    assert logged_out.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_five_bad_passwords_temporarily_lock_the_account(client, session):
    seed_admin(session)
    session.commit()

    for _ in range(5):
        response = client.post(
            "/api/v1/auth/login",
            json={"email": ADMIN_EMAIL, "password": "wrong-password"},
        )
        assert response.status_code == 401

    locked = client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    )
    assert locked.status_code == 423


def test_login_does_not_reveal_unknown_or_locked_accounts(client, session, monkeypatch):
    """MED-3 : même coût pour un compte inconnu, et blocage non révélé sans le bon mot de passe."""
    from backend.api.routers import auth as auth_router

    dummy_calls = []
    monkeypatch.setattr(auth_router, "verify_password_dummy", lambda password: dummy_calls.append(password))
    seed_admin(session)
    session.commit()

    unknown = client.post("/api/v1/auth/login", json={"email": "inconnu@tests.mnemia.org", "password": "whatever-password"})
    assert unknown.status_code == 401 and dummy_calls == ["whatever-password"]

    for _ in range(5):
        assert client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": "wrong-password"}).status_code == 401
    wrong_while_locked = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": "still-wrong"})
    assert wrong_while_locked.status_code == 401
    assert wrong_while_locked.json() == unknown.json()
    right_while_locked = client.post("/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert right_while_locked.status_code == 423
