"""Le chatbot et la recherche par page sont limités par compte (quota IA partagé, OCR coûteux)."""

from uuid import uuid4

import pytest
from fastapi import HTTPException

from backend.api import rate_limits
from backend.tests.search_factories import TEST_PASSWORD, make_user


@pytest.fixture
def student(session, client):
    user = make_user(session, ("student",))
    session.commit()
    response = client.post("/api/v1/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return user


@pytest.fixture
def calls(monkeypatch):
    seen = []

    def refuse(_request, _settings, **kwargs):
        seen.append(kwargs)
        raise HTTPException(status_code=429, detail="Trop de requêtes.", headers={"Retry-After": "60"})

    monkeypatch.setattr(rate_limits, "enforce_rate_limit", refuse)
    return seen


def csrf(client):
    return {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}


def test_chat_questions_are_rate_limited_per_user(client, student, calls):
    response = client.post(
        f"/api/v1/memoires/{uuid4()}/chat/messages",
        json={"question": "De quoi parle ce mémoire ?"},
        headers=csrf(client),
    )
    assert response.status_code == 429
    assert calls == [{
        "action": "chat", "ip_limit": None, "subject": str(student.id),
        "subject_limit": 30, "window_seconds": 3600,
    }]


def test_page_search_is_rate_limited_per_user(client, student, calls):
    response = client.post(
        "/api/v1/recherche/page",
        files={"fichier": ("page.png", b"x", "image/png")},
        headers=csrf(client),
    )
    assert response.status_code == 429
    assert calls[0]["action"] == "page_search" and calls[0]["subject"] == str(student.id)


def test_rate_limit_needs_a_session_first(client, calls):
    response = client.post("/api/v1/recherche/page", files={"fichier": ("page.png", b"x", "image/png")})
    assert response.status_code == 401
    assert calls == []
