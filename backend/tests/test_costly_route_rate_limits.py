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


@pytest.fixture
def staff(session, client):
    user = make_user(session, ("admin_staff",))
    session.commit()
    response = client.post("/api/v1/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text
    return user


def test_pdf_and_ocr_indexing_are_rate_limited_per_user(client, staff, calls):
    pdf = client.post(
        f"/api/v1/staff/memories/{uuid4()}/chat/index-pdf",
        files={"file": ("m.pdf", b"%PDF-1.4", "application/pdf")},
        headers=csrf(client),
    )
    pages = client.post(
        f"/api/v1/staff/memories/{uuid4()}/chat/index-pages",
        json={"document_id": str(uuid4()), "pages": [{"page_number": 1, "text": "x"}]},
        headers=csrf(client),
    )
    assert pdf.status_code == 429 and pages.status_code == 429
    assert [call["action"] for call in calls] == ["index", "index"]
    assert all(call["subject"] == str(staff.id) and call["subject_limit"] == 20 for call in calls)


def test_cf_connecting_ip_is_refused_from_an_untrusted_peer():
    from types import SimpleNamespace

    from backend.core.config import Settings
    from backend.services import rate_limit

    settings = Settings(
        app_env="test",
        jwt_secret_key="unit-test-secret-not-used-outside-the-test-suite-2026",
        rate_limit_client_ip_header="cf-connecting-ip",
        trusted_proxy_cidrs="10.0.0.0/8, fd00::/8",
    )
    request = lambda host: SimpleNamespace(client=SimpleNamespace(host=host))  # noqa: E731
    rate_limit._require_trusted_proxy(request("10.1.2.3"), settings)
    with pytest.raises(HTTPException) as refused:
        rate_limit._require_trusted_proxy(request("203.0.113.9"), settings)
    assert refused.value.status_code == 503
    open_settings = settings.model_copy(update={"trusted_proxy_cidrs": ""})
    rate_limit._require_trusted_proxy(request("203.0.113.9"), open_settings)


def test_new_rate_limits_must_be_positive_and_proxy_cidrs_valid():
    from backend.core.config import Settings

    base = {"app_env": "test", "jwt_secret_key": "unit-test-secret-not-used-outside-the-test-suite-2026"}
    for name in ("chat_rate_limit_per_user", "chat_rate_window_seconds",
                 "page_search_rate_limit_per_user", "page_search_rate_window_seconds",
                 "index_rate_limit_per_user", "index_rate_window_seconds"):
        with pytest.raises(ValueError, match=name.upper()):
            Settings(**base, **{name: 0})
    with pytest.raises(ValueError, match="TRUSTED_PROXY_CIDRS"):
        Settings(**base, trusted_proxy_cidrs="pas-une-plage")
