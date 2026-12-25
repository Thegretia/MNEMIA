from email.utils import parseaddr
from functools import lru_cache
from ipaddress import ip_address
from pathlib import Path
from typing import Literal
from urllib.parse import urlencode, urlsplit

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def _is_non_public_ip(hostname: str) -> bool:
    try:
        return not ip_address(hostname).is_global
    except ValueError:
        return False


def _is_public_https_origin(origin: str) -> bool:
    try:
        parsed = urlsplit(origin)
        parsed.port
    except ValueError:
        return False
    hostname = (parsed.hostname or "").casefold().rstrip(".")
    return bool(
        parsed.scheme == "https"
        and hostname
        and hostname not in {"localhost", "example", "invalid", "test"}
        and not hostname.endswith((".localhost", ".local", ".localdomain", ".example", ".invalid", ".test"))
        and not _is_non_public_ip(hostname)
        and parsed.username is None
        and parsed.password is None
        and parsed.path in {"", "/"}
        and not parsed.query
        and not parsed.fragment
    )


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        populate_by_name=True,
        extra="ignore",
    )

    app_name: str = "MNEMIA API"
    app_env: Literal["development", "test", "production"] = "development"
    database_url: str | None = None
    migration_database_url: str | None = None
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "mnemia"
    database_user: str = "mnemia"
    database_password: SecretStr = SecretStr("mnemia")
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str | None = None
    # Hosted providers are alternatives; Ollama remains local/self-hosted.
    chat_provider: Literal["openrouter", "groq", "ollama", "mistral", "cloudflare"] = "openrouter"
    embedding_provider: Literal["fastembed", "ollama", "mistral"] = "fastembed"
    openrouter_api_key: SecretStr | None = None
    openrouter_api_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_chat_model: str = "google/gemma-4-31b-it:free"
    openrouter_fallback_models: str = "z-ai/glm-5.3:free,nvidia/nemotron-3-ultra-550b-a55b:free"
    openrouter_reasoning_effort: Literal["low", "medium", "high"] = "low"
    openrouter_timeout_seconds: int = 90
    openrouter_max_tokens: int = 3000
    openrouter_deny_provider_data_collection: bool = True
    cloudflare_account_id: str | None = None
    cloudflare_api_token: SecretStr | None = None
    cloudflare_chat_model: str = "@cf/zai-org/glm-4.7-flash"
    cloudflare_timeout_seconds: int = 90
    cloudflare_max_tokens: int = 1200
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
    storage_backend: Literal["filesystem", "s3"] = "filesystem"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = Field(
        default=None,
        validation_alias=AliasChoices("S3_ENDPOINT_URL", "AWS_ENDPOINT_URL_S3"),
    )
    s3_region: str | None = Field(
        default=None, validation_alias=AliasChoices("S3_REGION", "AWS_REGION")
    )
    s3_access_key_id: SecretStr | None = Field(
        default=None, validation_alias=AliasChoices("S3_ACCESS_KEY_ID", "AWS_ACCESS_KEY_ID")
    )
    s3_secret_access_key: SecretStr | None = Field(
        default=None,
        validation_alias=AliasChoices("S3_SECRET_ACCESS_KEY", "AWS_SECRET_ACCESS_KEY"),
    )
    max_upload_bytes: int = 50 * 1024 * 1024
    max_import_files_per_batch: int = 20
    max_import_batch_bytes: int = 200 * 1024 * 1024
    axe1_model_version: str = "v1.2.0"
    axe1_service_url: str | None = None
    axe1_service_token: SecretStr | None = None
    axe1_service_timeout_seconds: int = 600
    rate_limit_enabled: bool = True
    auth_rate_limit_per_ip: int = 30
    auth_rate_limit_per_email: int = 10
    auth_rate_window_seconds: int = 900
    registration_rate_limit_per_ip: int = 5
    registration_rate_limit_per_email: int = 3
    registration_rate_window_seconds: int = 3600
    email_rate_limit_per_ip: int = 10
    email_rate_limit_per_email: int = 3
    email_rate_window_seconds: int = 3600
    import_rate_limit_per_ip: int = 30
    import_rate_limit_per_user: int = 10
    import_rate_window_seconds: int = 3600
    # Routes coûteuses ouvertes à tout compte connecté : quota IA partagé et OCR.
    chat_rate_limit_per_user: int = 30
    chat_rate_window_seconds: int = 3600
    page_search_rate_limit_per_user: int = 20
    page_search_rate_window_seconds: int = 3600
    rate_limit_client_ip_header: Literal["socket", "cf-connecting-ip"] = "socket"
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
        if self.axe1_service_url:
            axe1_url = urlsplit(self.axe1_service_url.strip())
            try:
                axe1_url.port
            except ValueError as exc:
                raise ValueError("AXE1_SERVICE_URL contient un port invalide.") from exc
            if (
                axe1_url.scheme not in {"http", "https"}
                or not axe1_url.hostname
                or axe1_url.username is not None
                or axe1_url.password is not None
                or axe1_url.query
                or axe1_url.fragment
            ):
                raise ValueError("AXE1_SERVICE_URL doit être une URL HTTP(S) sans identifiants ni paramètres.")
            if not self.axe1_service_token or len(self.axe1_service_token.get_secret_value().strip()) < 32:
                raise ValueError("AXE1_SERVICE_TOKEN doit être un secret d’au moins 32 caractères avec AXE1_SERVICE_URL.")
            if self.app_env == "production" and axe1_url.scheme != "https":
                raise ValueError("AXE1_SERVICE_URL doit utiliser HTTPS en production.")
        elif self.axe1_service_token:
            raise ValueError("AXE1_SERVICE_TOKEN est inutile sans AXE1_SERVICE_URL.")
        if not 30 <= self.axe1_service_timeout_seconds <= 1800:
            raise ValueError("AXE1_SERVICE_TIMEOUT_SECONDS doit être compris entre 30 et 1800.")
        if self.storage_backend == "s3":
            if not self.s3_bucket or not self.s3_bucket.strip():
                raise ValueError("S3_BUCKET est obligatoire avec STORAGE_BACKEND=s3.")
            if not self.s3_endpoint_url or not self.s3_endpoint_url.startswith("https://"):
                raise ValueError("AWS_ENDPOINT_URL_S3 doit contenir l’endpoint HTTPS fourni par Neon.")
            if not self.s3_region or not self.s3_region.strip():
                raise ValueError("AWS_REGION est obligatoire avec STORAGE_BACKEND=s3.")
            if not self.s3_access_key_id or not self.s3_access_key_id.get_secret_value().strip():
                raise ValueError("AWS_ACCESS_KEY_ID doit contenir l’identifiant d’accès S3 Neon.")
            if not self.s3_secret_access_key or not self.s3_secret_access_key.get_secret_value().strip():
                raise ValueError("AWS_SECRET_ACCESS_KEY doit contenir la clé secrète S3 Neon.")
        if self.app_env == "production":
            if not self.axe1_service_url:
                raise ValueError(
                    "En production, AXE1_SERVICE_URL doit désigner le service distant qui exécute le pipeline Axe 1."
                )
            secret = self.jwt_secret_key.get_secret_value()
            folded_secret = secret.strip().casefold()
            unsafe_markers = (
                "development-only-secret",
                "dev-secret",
                "change_me",
                "change-me",
                "change-this",
                "replace-this",
                "example-secret",
                "your-secret",
                "placeholder",
            )
            if len(secret.strip()) < 32 or any(marker in folded_secret for marker in unsafe_markers):
                raise ValueError("En production, JWT_SECRET_KEY doit être une clé unique d’au moins 32 caractères.")
            if not self.rate_limit_enabled:
                raise ValueError("En production, RATE_LIMIT_ENABLED doit rester true.")
            if self.rate_limit_client_ip_header != "cf-connecting-ip":
                raise ValueError(
                    "En production sur Render, RATE_LIMIT_CLIENT_IP_HEADER doit être cf-connecting-ip."
                )
            if not self.auth_cookie_secure:
                raise ValueError("En production, AUTH_COOKIE_SECURE doit être true (HTTPS requis).")
            frontend = urlsplit(self.frontend_base_url)
            try:
                frontend.port
            except ValueError as exc:
                raise ValueError("FRONTEND_BASE_URL contient un port invalide.") from exc
            hostname = (frontend.hostname or "").casefold().rstrip(".")
            try:
                frontend_ip = ip_address(hostname)
            except ValueError:
                frontend_ip = None
            if (
                frontend.scheme != "https"
                or not hostname
                or hostname in {"localhost", "example", "invalid", "test"}
                or hostname.endswith((".localhost", ".local", ".localdomain", ".example", ".invalid", ".test"))
                or (frontend_ip is not None and not frontend_ip.is_global)
                or frontend.username is not None
                or frontend.password is not None
                or frontend.query
                or frontend.fragment
            ):
                raise ValueError(
                    "En production, FRONTEND_BASE_URL doit être une URL HTTPS publique sans identifiants, query ni fragment."
                )
            origins = self.cors_origin_list
            if not origins or any(not _is_public_https_origin(origin) for origin in origins):
                raise ValueError("En production, CORS_ORIGINS doit contenir uniquement des origines HTTPS publiques.")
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
        if self.app_env == "production":
            sender = parseaddr(self.mail_from)[1]
            sender_domain = sender.rsplit("@", 1)[-1].casefold() if "@" in sender else ""
            if sender_domain in {"localhost", "example", "example.org", "example.com", "example.net", "invalid", "test"} or sender_domain.endswith((".local", ".localhost", ".localdomain", ".example", ".invalid", ".test", ".example.org", ".example.com", ".example.net")):
                raise ValueError("MAIL_FROM doit utiliser une adresse d’expéditeur réelle en production.")
            smtp_host = self.smtp_host.casefold().rstrip(".")
            if self.mail_backend == "smtp" and (
                smtp_host in {"localhost", "127.0.0.1", "::1", "smtp.example.org", "smtp.example.com", "smtp.example.net"}
                or smtp_host.endswith((".localhost", ".local", ".localdomain"))
            ):
                raise ValueError("SMTP_HOST doit désigner un relais réel en production.")
        positive_limits = {
            "AUTH_RATE_LIMIT_PER_IP": self.auth_rate_limit_per_ip,
            "AUTH_RATE_LIMIT_PER_EMAIL": self.auth_rate_limit_per_email,
            "AUTH_RATE_WINDOW_SECONDS": self.auth_rate_window_seconds,
            "REGISTRATION_RATE_LIMIT_PER_IP": self.registration_rate_limit_per_ip,
            "REGISTRATION_RATE_LIMIT_PER_EMAIL": self.registration_rate_limit_per_email,
            "REGISTRATION_RATE_WINDOW_SECONDS": self.registration_rate_window_seconds,
            "EMAIL_RATE_LIMIT_PER_IP": self.email_rate_limit_per_ip,
            "EMAIL_RATE_LIMIT_PER_EMAIL": self.email_rate_limit_per_email,
            "EMAIL_RATE_WINDOW_SECONDS": self.email_rate_window_seconds,
            "IMPORT_RATE_LIMIT_PER_IP": self.import_rate_limit_per_ip,
            "IMPORT_RATE_LIMIT_PER_USER": self.import_rate_limit_per_user,
            "IMPORT_RATE_WINDOW_SECONDS": self.import_rate_window_seconds,
            "CHAT_RATE_LIMIT_PER_USER": self.chat_rate_limit_per_user,
            "CHAT_RATE_WINDOW_SECONDS": self.chat_rate_window_seconds,
            "PAGE_SEARCH_RATE_LIMIT_PER_USER": self.page_search_rate_limit_per_user,
            "PAGE_SEARCH_RATE_WINDOW_SECONDS": self.page_search_rate_window_seconds,
        }
        for setting_name, value in positive_limits.items():
            if value < 1:
                raise ValueError(f"{setting_name} doit être supérieur à zéro.")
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
        if self.chat_provider == "cloudflare":
            account_id = (self.cloudflare_account_id or "").strip()
            token = (
                self.cloudflare_api_token.get_secret_value().strip()
                if self.cloudflare_api_token
                else ""
            )
            if not account_id or not token:
                raise ValueError(
                    "CLOUDFLARE_ACCOUNT_ID et CLOUDFLARE_API_TOKEN sont requis avec CHAT_PROVIDER=cloudflare."
                )
            if not 1 <= self.cloudflare_timeout_seconds <= 180:
                raise ValueError("CLOUDFLARE_TIMEOUT_SECONDS doit être compris entre 1 et 180.")
            if not 100 <= self.cloudflare_max_tokens <= 4000:
                raise ValueError("CLOUDFLARE_MAX_TOKENS doit être compris entre 100 et 4 000.")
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
        if self.chat_provider == "cloudflare":
            return f"cloudflare:{self.cloudflare_chat_model}"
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
            return self._normalize_postgres_url(self.database_url)
        return URL.create(
            "postgresql+psycopg",
            username=self.database_user,
            password=self.database_password.get_secret_value(),
            host=self.database_host,
            port=self.database_port,
            database=self.database_name,
        ).render_as_string(hide_password=False)

    @property
    def sqlalchemy_migration_database_url(self) -> str:
        """Prefer Neon direct connections for Alembic; runtime may use a pooler URL."""
        return self._normalize_postgres_url(self.migration_database_url or self.sqlalchemy_database_url)

    @staticmethod
    def _normalize_postgres_url(value: str) -> str:
        # Neon and Render commonly provide `postgres://` or `postgresql://`; this
        # project installs psycopg 3, not psycopg2.
        if value.startswith("postgres://"):
            return "postgresql+psycopg://" + value.removeprefix("postgres://")
        if value.startswith("postgresql://"):
            return "postgresql+psycopg://" + value.removeprefix("postgresql://")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
