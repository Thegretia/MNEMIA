import pytest
from pydantic import ValidationError

from backend.core.config import DEVELOPMENT_JWT_SECRET, Settings
from backend.tests.test_seed_and_auth import ADMIN_EMAIL, ADMIN_PASSWORD, seed_admin


@pytest.mark.parametrize(
    "secret", [DEVELOPMENT_JWT_SECRET, "too-short", "CHANGE_ME_" + "x" * 40]
)
def test_production_rejects_unsafe_jwt_secrets(secret):
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(
            _env_file=None,
            app_env="production",
            auth_cookie_secure=True,
            jwt_secret_key=secret,
        )


def test_production_rejects_the_implicit_default_jwt_secret(monkeypatch):
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with pytest.raises(ValidationError, match="JWT_SECRET_KEY"):
        Settings(_env_file=None, app_env="production", auth_cookie_secure=True)


def test_production_accepts_an_explicit_jwt_secret():
    settings = Settings(
        _env_file=None,
        app_env="production",
        auth_cookie_secure=True,
        jwt_secret_key="production-test-key-that-is-not-the-development-default",
    )
    assert settings.app_env == "production"


def test_development_still_accepts_the_builtin_secret():
    settings = Settings(
        _env_file=None,
        app_env="development",
        jwt_secret_key=DEVELOPMENT_JWT_SECRET,
        auth_cookie_secure=False,
    )
    assert settings.jwt_secret_key.get_secret_value() == DEVELOPMENT_JWT_SECRET


def test_logout_rejects_a_non_ascii_csrf_header(client, session):
    seed_admin(session)
    session.commit()
    assert client.post(
        "/api/v1/auth/login",
        json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD},
    ).status_code == 200

    response = client.post(
        "/api/v1/auth/logout",
        headers={"X-CSRF-Token": b"\xff"},
    )
    assert response.status_code == 403
    assert client.get("/api/v1/auth/me").status_code == 200
