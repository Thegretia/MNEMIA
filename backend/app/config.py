import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path


def _load_dotenv() -> None:
    env = Path(__file__).resolve().parent.parent / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    env: str = os.environ.get("ENV", "dev")
    # En dev sans SECRET_KEY, une clé aléatoire est générée (les sessions sautent au redémarrage).
    secret_key: str = os.environ.get("SECRET_KEY") or secrets.token_urlsafe(48)
    database_url: str = os.environ.get("DATABASE_URL", "sqlite:///./mnemia.db")
    frontend_url: str = os.environ.get("FRONTEND_URL", "http://localhost:5173")
    cors_origins: list[str] = field(
        default_factory=lambda: [
            o.strip()
            for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",")
            if o.strip()
        ]
    )
    upload_dir: str = os.environ.get("UPLOAD_DIR", "./storage/uploads")
    max_upload_mb: int = _int("MAX_UPLOAD_MB", 50)
    max_failed_logins: int = _int("MAX_FAILED_LOGINS", 5)
    lock_minutes: int = _int("LOCK_MINUTES", 15)
    access_token_minutes: int = _int("ACCESS_TOKEN_MINUTES", 480)
    confirm_token_hours: int = _int("CONFIRM_TOKEN_HOURS", 48)
    smtp_host: str = os.environ.get("SMTP_HOST", "")
    smtp_port: int = _int("SMTP_PORT", 587)
    smtp_user: str = os.environ.get("SMTP_USER", "")
    smtp_password: str = os.environ.get("SMTP_PASSWORD", "")
    mail_from: str = os.environ.get("MAIL_FROM", "MNEMIA <no-reply@enspd-udo.cm>")
    pipeline_step_delay_ms: int = _int("PIPELINE_STEP_DELAY_MS", 0)

    @property
    def is_prod(self) -> bool:
        return self.env == "prod"


settings = Settings()

if settings.is_prod and not os.environ.get("SECRET_KEY"):
    raise RuntimeError("SECRET_KEY est obligatoire quand ENV=prod")
