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
