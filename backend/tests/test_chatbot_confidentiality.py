"""Les passages d'un mémoire confidentiel ou sous embargo ne partent jamais vers une IA externe."""

from datetime import date, timedelta

import pytest

from backend.core.config import Settings
from backend.domain.enums import AccessLevel
from backend.services.chatbot import rag
from backend.tests.search_factories import TEST_PASSWORD, make_memory, make_user

TODAY = date(2026, 12, 20)


def chat_settings(provider: str) -> Settings:
    return Settings(_env_file=None, app_env="test", chat_provider=provider)


@pytest.mark.parametrize(
    ("access", "embargo_until"),
    [
        (AccessLevel.CONFIDENTIAL, None),
        (AccessLevel.EMBARGOED, TODAY),
        (AccessLevel.EMBARGOED, TODAY + timedelta(days=30)),
    ],
)
@pytest.mark.parametrize("provider", ["openrouter", "groq", "mistral"])
def test_protected_memory_is_refused_for_external_providers(session, access, embargo_until, provider):
    memory = make_memory(session, "Mémoire protégé", access=access, embargo_until=embargo_until)
    with pytest.raises(rag.ChatExternalProviderForbidden):
        rag.ensure_provider_allowed(memory, chat_settings(provider), TODAY)


def test_self_hosted_provider_may_read_protected_memory(session):
    memory = make_memory(session, "Mémoire confidentiel", access=AccessLevel.CONFIDENTIAL)
    rag.ensure_provider_allowed(memory, chat_settings("ollama"), TODAY)


@pytest.mark.parametrize(
    ("access", "embargo_until"),
    [(AccessLevel.NORMAL, None), (AccessLevel.EMBARGOED, TODAY - timedelta(days=1))],
)
def test_open_memory_may_use_external_provider(session, access, embargo_until):
    memory = make_memory(session, "Mémoire ouvert", access=access, embargo_until=embargo_until)
    rag.ensure_provider_allowed(memory, chat_settings("openrouter"), TODAY)


def test_staff_question_on_confidential_memory_returns_403(session, client, settings):
    settings.chat_provider = "openrouter"
    staff = make_user(session, ("admin_staff",))
    memory = make_memory(session, "Mémoire confidentiel", access=AccessLevel.CONFIDENTIAL)
    session.commit()
    login = client.post("/api/v1/auth/login", json={"email": staff.email, "password": TEST_PASSWORD})
    assert login.status_code == 200, login.text

    response = client.post(
        f"/api/v1/memoires/{memory.id}/chat/messages",
        json={"question": "Quel est le sujet ?"},
        headers={"X-CSRF-Token": client.cookies.get("mnemia_csrf")},
    )

    assert response.status_code == 403
    assert "confidentiel" in response.json()["detail"]


def test_external_embeddings_refused_for_protected_memory(session):
    memory = make_memory(session, "Mémoire confidentiel", access=AccessLevel.CONFIDENTIAL)
    settings = chat_settings("ollama")
    with pytest.raises(rag.ChatExternalProviderForbidden):
        rag.ensure_provider_allowed(memory, settings, TODAY, provider="mistral")
    rag.ensure_provider_allowed(memory, settings, TODAY, provider="fastembed")
