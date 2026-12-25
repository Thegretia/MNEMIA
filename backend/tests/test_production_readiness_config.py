from pydantic import SecretStr, ValidationError
import pytest

from backend.core.config import Settings


def production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "production",
        "jwt_secret_key": SecretStr("a-unique-production-jwt-key-with-more-than-32-bytes"),
        "auth_cookie_secure": True,
        "frontend_base_url": "https://mnemia.org",
        "cors_origins": "https://mnemia.org",
        "axe1_service_url": "https://axe1.example.org",
        "axe1_service_token": SecretStr("test-axe1-service-token-with-over-32-characters"),
        "rate_limit_client_ip_header": "cf-connecting-ip",
        "mail_backend": "brevo",
        "mail_from": "MNEMIA <no-reply@mnemia.org>",
        "brevo_api_key": SecretStr("test-brevo-api-key"),
    }
    values.update(overrides)
    return Settings(**values)


def test_production_accepts_https_frontend_brevo_and_unique_jwt() -> None:
    settings = production_settings()

    assert settings.app_env == "production"
    assert settings.mail_backend == "brevo"


def test_production_accepts_real_tls_smtp_configuration() -> None:
    settings = production_settings(
        mail_backend="smtp",
        smtp_host="smtp.mailprovider.com",
        smtp_starttls=True,
        smtp_ssl=False,
    )

    assert settings.mail_backend == "smtp"


@pytest.mark.parametrize(
    "override",
    [
        {"jwt_secret_key": SecretStr("development-only-secret-change-this-before-deployment-2026")},
        {"jwt_secret_key": SecretStr("too-short")},
        {"auth_cookie_secure": False},
        {"frontend_base_url": "http://mnemia.example.org"},
        {"frontend_base_url": "https://localhost:5173"},
        {"cors_origins": "http://mnemia.example.org"},
        {"cors_origins": "https://mnemia.example"},
        {"mail_backend": "console"},
        {"mail_backend": "smtp", "smtp_host": "localhost"},
        {"mail_backend": "smtp", "smtp_host": "smtp.mailprovider.com", "smtp_starttls": False},
        {"brevo_api_key": None},
        {"rate_limit_enabled": False},
        {"rate_limit_client_ip_header": "socket"},
        {"mail_from": "MNEMIA <no-reply@mnemia.local>"},
        {"chat_rate_limit_per_user": 0},
        {"chat_rate_window_seconds": 0},
        {"page_search_rate_limit_per_user": 0},
        {"page_search_rate_window_seconds": 0},
    ],
)
def test_production_rejects_unsafe_or_incomplete_settings(override: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        production_settings(**override)


def test_interactive_docs_are_disabled_in_production() -> None:
    from backend.api.main import create_app

    paths = {getattr(route, "path", None) for route in create_app(production_settings()).routes}
    assert not paths & {"/docs", "/redoc", "/openapi.json"}

    dev_paths = {getattr(route, "path", None) for route in create_app(Settings(_env_file=None)).routes}
    assert {"/docs", "/redoc", "/openapi.json"} <= dev_paths
