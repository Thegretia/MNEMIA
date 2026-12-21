from email.utils import parseaddr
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
    celery_broker_url: str | None = None
    # OpenRouter fournit le chat; FastEmbed calcule localement les vecteurs.
    chat_provider: Literal["openrouter", "groq", "ollama", "mistral"] = "openrouter"
    embedding_provider: Literal["fastembed", "ollama", "mistral"] = "fastembed"
    openrouter_api_key: SecretStr | None = None
    openrouter_api_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_chat_model: str = "google/gemma-4-31b-it:free"
    openrouter_fallback_models: str = "z-ai/glm-5.3:free,nvidia/nemotron-3-ultra-550b-a55b:free"
    openrouter_reasoning_effort: Literal["low", "medium", "high"] = "low"
    openrouter_timeout_seconds: int = 90
    openrouter_max_tokens: int = 3000
    openrouter_deny_provider_data_collection: bool = True
    groq_api_key: SecretStr | None = None
    groq_api_base_url: str = "https://api.groq.com/openai/v1"
    groq_chat_model: str = "openai/gpt-oss-120b"
    groq_timeout_seconds: int = 90
    groq_max_completion_tokens: int = 1000
    fastembed_model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    fastembed_cache_dir: Path = PROJECT_ROOT / "backend" / "var" / "models" / "fastembed"
    fastembed_threads: int = 2
    fastembed_max_input_tokens: int = 112
    fastembed_package_version: str = "0.10.0"
    ollama_base_url: str = "http://localhost:11434"
    ollama_chat_model: str = "qwen3:4b"
    ollama_embedding_model: str = "bge-m3"
    ollama_timeout_seconds: int = 300
    ollama_max_tokens: int = 256
    # Mistral remains an optional provider when an account has API access.
    mistral_api_key: SecretStr | None = None
    mistral_api_base_url: str = "https://api.mistral.ai/v1"
    mistral_chat_model: str = "mistral-small-latest"
    mistral_embedding_model: str = "mistral-embed"
    mistral_timeout_seconds: int = 45
    chat_retrieval_top_k: int = 5
    chat_chunk_chars: int = 500
    chat_chunk_overlap_chars: int = 80
    chat_min_similarity: float = 0.32
    chat_history_messages: int = 4
    chat_history_message_chars: int = 1200
    jwt_secret_key: SecretStr = SecretStr(
        "development-only-secret-change-this-before-deployment-2026"
    )
    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_minutes: int = 30
    auth_cookie_name: str = "mnemia_access"
    csrf_cookie_name: str = "mnemia_csrf"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    cors_origins: str = (
        "http://localhost:5173,http://127.0.0.1:5173,"
        "http://localhost:8000,http://127.0.0.1:8000"
    )
    storage_root: Path = PROJECT_ROOT / "backend" / "var" / "documents"
    max_upload_bytes: int = 50 * 1024 * 1024
    max_import_files_per_batch: int = 20
    max_import_batch_bytes: int = 200 * 1024 * 1024
    # Comptes : liens envoyés par e-mail (confirmation d’adresse, réinitialisation).
    frontend_base_url: str = "http://localhost:5173"
    frontend_confirm_email_path: str = "/confirmer-email"
    frontend_reset_password_path: str = "/reinitialiser-mot-de-passe"
    email_confirmation_token_hours: int = 48
    password_reset_token_minutes: int = 30
    # Envoi des e-mails : console pour le développement, SMTP ou API REST Brevo.
    mail_backend: Literal["console", "smtp", "brevo"] = "console"
    mail_from: str = "MNEMIA <no-reply@mnemia.local>"
    brevo_api_key: SecretStr | None = None
    brevo_api_base_url: str = "https://api.brevo.com/v3"
    brevo_timeout_seconds: int = 15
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
            if self.mail_backend not in {"smtp", "brevo"}:
                raise ValueError(
                    "En production, configure MAIL_BACKEND=smtp ou MAIL_BACKEND=brevo "
                    "pour livrer les e-mails de compte."
                )
        if not 1 <= self.brevo_timeout_seconds <= 60:
            raise ValueError("BREVO_TIMEOUT_SECONDS doit être compris entre 1 et 60.")
        if self.mail_backend == "brevo":
            sender = parseaddr(self.mail_from)[1]
            if not self.brevo_api_key or not self.brevo_api_key.get_secret_value().strip():
                raise ValueError("BREVO_API_KEY doit être renseignée avec MAIL_BACKEND=brevo.")
            if not sender or "@" not in sender:
                raise ValueError("MAIL_FROM doit contenir une adresse expéditeur valide pour Brevo.")
            if not self.brevo_api_base_url.startswith("https://"):
                raise ValueError("BREVO_API_BASE_URL doit utiliser HTTPS.")
        if not 1 <= self.smtp_port <= 65535:
            raise ValueError("SMTP_PORT doit être compris entre 1 et 65535.")
        if not 1 <= self.smtp_timeout_seconds <= 60:
            raise ValueError("SMTP_TIMEOUT_SECONDS doit être compris entre 1 et 60.")
        smtp_username_set = bool(self.smtp_username and self.smtp_username.strip())
        smtp_password_set = bool(
            self.smtp_password and self.smtp_password.get_secret_value().strip()
        )
        if smtp_username_set != smtp_password_set:
            raise ValueError("Configure ensemble SMTP_USERNAME et SMTP_PASSWORD, ou laisse les deux vides.")
        if self.mail_backend == "smtp":
            sender = parseaddr(self.mail_from)[1]
            if not self.smtp_host.strip():
                raise ValueError("SMTP_HOST doit être renseigné avec MAIL_BACKEND=smtp.")
            if not sender or "@" not in sender:
                raise ValueError("MAIL_FROM doit contenir une adresse e-mail valide.")
            if self.smtp_ssl and self.smtp_starttls:
                raise ValueError("Choisis SMTP_SSL ou SMTP_STARTTLS, pas les deux.")
            if not self.smtp_ssl and not self.smtp_starttls:
                raise ValueError("Le SMTP doit utiliser TLS via SMTP_STARTTLS ou SMTP_SSL.")
        if not 1 <= self.chat_retrieval_top_k <= 20:
            raise ValueError("CHAT_RETRIEVAL_TOP_K doit être compris entre 1 et 20.")
        if not 400 <= self.chat_chunk_chars <= 10_000:
            raise ValueError("CHAT_CHUNK_CHARS doit être compris entre 400 et 10 000.")
        if not 0 <= self.chat_chunk_overlap_chars < self.chat_chunk_chars:
            raise ValueError("CHAT_CHUNK_OVERLAP_CHARS doit être inférieur à CHAT_CHUNK_CHARS.")
        if not 0 <= self.chat_min_similarity <= 1:
            raise ValueError("CHAT_MIN_SIMILARITY doit être compris entre 0 et 1.")
        if not 0 <= self.chat_history_messages <= 20:
            raise ValueError("CHAT_HISTORY_MESSAGES doit être compris entre 0 et 20.")
        if not 100 <= self.chat_history_message_chars <= 4000:
            raise ValueError("CHAT_HISTORY_MESSAGE_CHARS doit être compris entre 100 et 4 000.")
        if len(self.openrouter_fallback_model_list) > 3:
            raise ValueError("OPENROUTER_FALLBACK_MODELS accepte au plus trois modèles de secours.")
        if any(not model.endswith(":free") for model in self.openrouter_fallback_model_list):
            raise ValueError("OPENROUTER_FALLBACK_MODELS doit contenir uniquement des modèles gratuits (:free).")
        if self.openrouter_timeout_seconds < 1:
            raise ValueError("OPENROUTER_TIMEOUT_SECONDS doit être supérieur à zéro.")
        if not 100 <= self.openrouter_max_tokens <= 4000:
            raise ValueError("OPENROUTER_MAX_TOKENS doit être compris entre 100 et 4 000.")
        if self.groq_timeout_seconds < 1:
            raise ValueError("GROQ_TIMEOUT_SECONDS doit être supérieur à zéro.")
        if not 100 <= self.groq_max_completion_tokens <= 4000:
            raise ValueError("GROQ_MAX_COMPLETION_TOKENS doit être compris entre 100 et 4 000.")
        if self.fastembed_threads < 1:
            raise ValueError("FASTEMBED_THREADS doit être supérieur à zéro.")
        if not 1 <= self.max_upload_bytes <= 50 * 1024 * 1024:
            raise ValueError("MAX_UPLOAD_BYTES doit être compris entre 1 octet et 50 Mio.")
        if not 1 <= self.max_import_files_per_batch <= 50:
            raise ValueError("MAX_IMPORT_FILES_PER_BATCH doit être compris entre 1 et 50.")
        if self.max_import_batch_bytes < self.max_upload_bytes:
            raise ValueError("MAX_IMPORT_BATCH_BYTES doit être au moins égal à MAX_UPLOAD_BYTES.")
        if self.max_import_batch_bytes > 1024 * 1024 * 1024:
            raise ValueError("MAX_IMPORT_BATCH_BYTES ne peut pas dépasser 1 Gio.")
        if not 16 <= self.fastembed_max_input_tokens <= 112:
            raise ValueError("FASTEMBED_MAX_INPUT_TOKENS doit être compris entre 16 et 112 pour rester sous la limite du MiniLM configuré.")
        if self.ollama_timeout_seconds < 1:
            raise ValueError("OLLAMA_TIMEOUT_SECONDS doit être supérieur à zéro.")
        if not 100 <= self.ollama_max_tokens <= 1000:
            raise ValueError("OLLAMA_MAX_TOKENS doit être compris entre 100 et 1 000.")
        return self

    def frontend_url(self, path: str, **query: str) -> str:
        url = f"{self.frontend_base_url.rstrip('/')}/{path.lstrip('/')}"
        return f"{url}?{urlencode(query)}" if query else url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def openrouter_fallback_model_list(self) -> list[str]:
        return [
            model
            for model in dict.fromkeys(
                model.strip()
                for model in self.openrouter_fallback_models.split(",")
                if model.strip() and model.strip() != self.openrouter_chat_model
            )
        ]

    @property
    def active_chat_model(self) -> str:
        if self.chat_provider == "openrouter":
            return f"openrouter:{self.openrouter_chat_model}"
        if self.chat_provider == "groq":
            return f"groq:{self.groq_chat_model}"
        if self.chat_provider == "ollama":
            return f"ollama:{self.ollama_chat_model}"
        return f"mistral:{self.mistral_chat_model}"

    @property
    def active_embedding_model(self) -> str:
        if self.embedding_provider == "fastembed":
            return f"fastembed:{self.fastembed_package_version}:{self.fastembed_model}"
        if self.embedding_provider == "ollama":
            return f"ollama:{self.ollama_embedding_model}"
        return f"mistral:{self.mistral_embedding_model}"

    @property
    def active_index_profile(self) -> str:
        """Separate vectors created with different model or chunking settings."""
        return (
            f"{self.active_embedding_model}:chunks-v2-"
            f"c{self.chat_chunk_chars}-o{self.chat_chunk_overlap_chars}-"
            f"t{self.fastembed_max_input_tokens if self.embedding_provider == 'fastembed' else 0}"
        )

    @property
    def active_celery_broker_url(self) -> str:
        """Use a dedicated broker URL when configured; otherwise reuse Redis locally."""
        return self.celery_broker_url or self.redis_url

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
