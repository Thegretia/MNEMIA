from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "MNEMIA API"
    app_env: Literal["development", "test", "production"] = "development"
    database_url: str | None = None
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "mnemia"
    database_user: str = "mnemia"
    database_password: SecretStr = SecretStr("mnemia")
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret_key: SecretStr = SecretStr(
        "development-only-secret-change-this-before-deployment-2026"
    )
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_minutes: int = 30
    auth_cookie_name: str = "mnemia_access"
    csrf_cookie_name: str = "mnemia_csrf"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    storage_root: Path = PROJECT_ROOT / "backend" / "var" / "documents"
    max_upload_bytes: int = 50 * 1024 * 1024
    # Comptes : liens envoyés par e-mail (confirmation d’adresse, réinitialisation).
    frontend_base_url: str = "http://localhost:5173"
    frontend_confirm_email_path: str = "/confirmer-email"
    frontend_reset_password_path: str = "/reinitialiser-mot-de-passe"
    email_confirmation_token_hours: int = 48
    password_reset_token_minutes: int = 30
    # Envoi des e-mails : "console" écrit le message dans les journaux (développement),
    # "smtp" utilise le serveur configuré ci-dessous.
    mail_backend: Literal["console", "smtp"] = "console"
    mail_from: str = "MNEMIA <no-reply@mnemia.local>"
    smtp_host: str = "localhost"
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = True
    smtp_ssl: bool = False
    smtp_timeout_seconds: int = 10
    seed_superadmin_email: str | None = None
    seed_superadmin_password: SecretStr | None = None
    seed_superadmin_name: str = "MNEMIA Super Administrateur"

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.app_env == "production":
            secret = self.jwt_secret_key.get_secret_value()
            if len(secret) < 32 or "change_me" in secret.casefold():
                raise ValueError("En production, JWT_SECRET_KEY doit être une clé unique d’au moins 32 caractères.")
            if not self.auth_cookie_secure:
                raise ValueError("En production, AUTH_COOKIE_SECURE doit être true (HTTPS requis).")
        return self

    def frontend_url(self, path: str, **query: str) -> str:
        url = f"{self.frontend_base_url.rstrip('/')}/{path.lstrip('/')}"
        return f"{url}?{urlencode(query)}" if query else url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def sqlalchemy_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return URL.create(
            "postgresql+psycopg",
            username=self.database_user,
            password=self.database_password.get_secret_value(),
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        ).render_as_string(hide_password=False)


@lru_cache
def get_settings() -> Settings:
    return Settings()
