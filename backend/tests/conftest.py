from collections.abc import Generator
from functools import partial

import anyio
import httpx2
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from backend.api.main import create_app
from backend.core.config import Settings, get_settings
from backend.db.base import Base
import backend.db.models  # noqa: F401 - register every model
from backend.db.session import get_db
from backend.services.email import OutgoingEmail, get_mailer


class SyncASGIClient:
    """Small sync facade around httpx2's async in-process ASGI transport."""

    def __init__(self, app):
        self._portal_manager = anyio.from_thread.start_blocking_portal()
        self._portal = self._portal_manager.__enter__()
        self._client = httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app),
            base_url="http://testserver",
        )

    @property
    def cookies(self):
        return self._client.cookies

    def request(self, method: str, url: str, **kwargs):
        return self._portal.call(partial(self._client.request, method, url, **kwargs))

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)

    def patch(self, url: str, **kwargs):
        return self.request("PATCH", url, **kwargs)

    def close(self) -> None:
        self._portal.call(self._client.aclose)
        self._portal_manager.__exit__(None, None, None)


@pytest.fixture
def settings() -> Settings:
    return Settings(
        app_env="test",
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret_key="unit-test-secret-not-used-outside-the-test-suite-2026",
        auth_cookie_secure=False,
        cors_origins="http://localhost:5173",
    )


@pytest.fixture
def engine(tmp_path):
    test_engine = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'api-tests.sqlite3'}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(test_engine)
    yield test_engine
    Base.metadata.drop_all(test_engine)
    test_engine.dispose()


@pytest.fixture
def session(engine) -> Generator[Session, None, None]:
    with Session(engine, expire_on_commit=False) as db:
        yield db


class OutboxMailer:
    """Remplace l’envoi réel : les tests lisent les e-mails dans ``messages``."""

    def __init__(self) -> None:
        self.messages: list[OutgoingEmail] = []

    def send(self, message: OutgoingEmail) -> None:
        self.messages.append(message)


@pytest.fixture
def outbox() -> OutboxMailer:
    return OutboxMailer()


@pytest.fixture
def app(engine, settings, outbox):
    application = create_app(settings)

    def override_get_db():
        with Session(engine, autoflush=False, expire_on_commit=False) as db:
            yield db

    application.dependency_overrides[get_db] = override_get_db
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_mailer] = lambda: outbox
    yield application
    application.dependency_overrides.clear()


@pytest.fixture
def client(app) -> Generator[SyncASGIClient, None, None]:
    test_client = SyncASGIClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()


# --------------------------------------------------------------------------------------
# Fixtures PostgreSQL (sous-axe 2.4). Sans TEST_DATABASE_URL, les tests concernés sont
# ignorés : une phase de recherche n'est alors PAS validée.
# --------------------------------------------------------------------------------------
import os  # noqa: E402

from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import make_url  # noqa: E402


def alembic_config() -> Config:
    return Config("backend/alembic.ini")


def run_alembic(url: str, action, *args) -> None:
    """Run Alembic on the supplied disposable database, never on a developer's .env target."""
    parsed_url = make_url(url)
    if parsed_url.get_backend_name() == "postgresql" and not (parsed_url.database or "").endswith("_test"):
        raise RuntimeError("Refus d'exécuter une migration de test PostgreSQL hors d'une base *_test.")
    mp = pytest.MonkeyPatch()
    mp.setenv("DATABASE_URL", url)
    mp.setenv("MIGRATION_DATABASE_URL", url)
    get_settings.cache_clear()
    try:
        action(alembic_config(), *args)
    finally:
        mp.undo()
        get_settings.cache_clear()


@pytest.fixture(scope="session")
def pg_url() -> str:
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL non défini : tests PostgreSQL ignorés (phase non validée).")
    database = make_url(url).database or ""
    if not database.endswith("_test"):
        raise RuntimeError(
            f"Refus d'agir : la base « {database} » n'est pas une base jetable (nom en *_test)."
        )
    return url


@pytest.fixture(scope="session")
def pg_engine(pg_url):
    """Base jetable remise à zéro puis migrée jusqu'à la dernière révision."""
    engine = create_engine(pg_url, pool_pre_ping=True)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    run_alembic(pg_url, command.upgrade, "head")
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture
def pg_session(pg_engine) -> Generator[Session, None, None]:
    with Session(pg_engine, autoflush=False, expire_on_commit=False) as db:
        yield db
    names = ", ".join(f'"{table.name}"' for table in Base.metadata.sorted_tables)
    with pg_engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {names} RESTART IDENTITY CASCADE"))


@pytest.fixture
def pg_client(pg_engine, pg_session, settings) -> Generator[SyncASGIClient, None, None]:
    """Client HTTP sur l'application réelle et PostgreSQL ; la date est fixée au 16/12/2026."""
    from datetime import date

    from backend.api.routers.memories import get_today

    app = create_app(settings)

    def override_get_db():
        with Session(pg_engine, autoflush=False, expire_on_commit=False) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_today] = lambda: date(2026, 12, 16)
    test_client = SyncASGIClient(app)
    try:
        yield test_client
    finally:
        test_client.close()
        app.dependency_overrides.clear()
