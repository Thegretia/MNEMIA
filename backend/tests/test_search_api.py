"""Endpoints /api/v1/memoires et /api/v1/references sur l'application réelle (testing.md §4, §6)."""

import json

import pytest
from sqlalchemy import select, update

from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus
from backend.tests.search_factories import TEST_PASSWORD, make_memory, make_program, make_user

SEARCH = "/api/v1/memoires"
ITEM_KEYS = {
    "id", "theme", "resume", "annee", "filiere", "auteurs", "encadrants",
    "status", "acces", "embargo_until", "created_at", "pdf_filename", "pdf_url",
}


def login(client, user):
    response = client.post("/api/v1/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    assert response.status_code == 200, response.text


@pytest.fixture
def student(pg_session, pg_client):
    user = make_user(pg_session, ("student",))
    login(pg_client, user)
    return user


def error(response, status, code):
    assert response.status_code == status, response.text
    detail = response.json()["detail"]
    assert set(detail) == {"code", "message"} and detail["code"] == code
    assert detail["message"]
    return detail


def test_requires_authentication_and_revoked_session(pg_client, pg_session):
    assert pg_client.get(SEARCH).status_code == 401
    assert pg_client.get("/api/v1/references").status_code == 401
    user = make_user(pg_session, ("student",))
    login(pg_client, user)
    assert pg_client.get(SEARCH).status_code == 200
    csrf = pg_client.cookies.get("mnemia_csrf")
    assert pg_client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    assert pg_client.get(SEARCH).status_code == 401


def test_exact_json_shape(pg_client, pg_session, student):
    program = make_program(pg_session, "SDIA", "Sciences des Données et Intelligence Artificielle")
    staff = make_user(pg_session, ("admin_staff",))
    make_memory(
        pg_session, "Détection de fissures", abstract="Résumé", year=2025, program=program,
        authors=("Marie Kamga", "Jean Biya"), supervisors=("Paul Ngassa",), pdf=True, uploader=staff,
    )
    body = pg_client.get(SEARCH, params={"q": "mémoires de 2025 sur la détection de fissures, filière SDIA"}).json()

    assert set(body) == {"items", "total", "page", "page_size", "interpretation"}  # pas de counts
    assert (body["total"], body["page"], body["page_size"]) == (1, 1, 20)
    assert body["interpretation"] == {
        "mots_cles": ["detection", "fissures"], "annees": [2025],
        "filieres": ["SDIA"], "auteurs": [], "encadrants": [],
    }
    item = body["items"][0]
    assert set(item) == ITEM_KEYS
    assert item["resume"] == "Résumé" and item["annee"] == 2025
    assert item["filiere"] == {"code": "SDIA", "libelle": "Sciences des Données et Intelligence Artificielle", "affichage": "SDIA"}
    assert item["auteurs"] == ["Marie Kamga", "Jean Biya"] and item["encadrants"] == ["Paul Ngassa"]
    assert (item["status"], item["acces"], item["embargo_until"]) == ("publie", "normal", None)
    assert item["pdf_url"] == f"/api/v1/memoires/{item['id']}/pdf"
    assert item["pdf_filename"] == "fictif.pdf"
    assert item["created_at"].endswith("Z") or "+" in item["created_at"]
    assert "storage_key" not in json.dumps(body)


def test_missing_values_are_null_or_empty_and_pdf_url_null(pg_client, pg_session, student):
    make_memory(pg_session, "Sujet nu")
    item = pg_client.get(SEARCH).json()["items"][0]
    assert item["resume"] is None and item["annee"] is None and item["filiere"] is None
    assert item["auteurs"] == [] and item["encadrants"] == []
    assert item["pdf_filename"] is None and item["pdf_url"] is None


def test_no_result_is_a_normal_empty_answer_r8(pg_client, pg_session, student):
    response = pg_client.get(SEARCH, params={"q": "introuvable"})
    assert response.status_code == 200
    assert response.json()["items"] == [] and response.json()["total"] == 0


def test_page_beyond_the_end(pg_client, pg_session, student):
    make_memory(pg_session, "Seul")
    body = pg_client.get(SEARCH, params={"page": "5"}).json()
    assert body["items"] == [] and body["total"] == 1 and body["page"] == 5


@pytest.mark.parametrize(
    ("param", "value"),
    [("annee", "abc"), ("annee", "1989"), ("filiere", "zzz"), ("page", "0"), ("page_size", "101"),
     ("theme", "x" * 201), ("auteur", "%"), ("encadrant", "x" * 201)],
)
def test_bad_filter_is_422_with_code_and_message(pg_client, student, param, value):
    error(pg_client.get(SEARCH, params={param: value}), 422, "bad_filter")


def test_bad_query_is_422(pg_client, student):
    error(pg_client.get(SEARCH, params={"q": "a" * 201}), 422, "bad_query")


def test_reserved_filters_are_403_and_audited_without_the_input(pg_client, pg_session, student):
    secret = "phrase-saisie-secrete"
    response = pg_client.get(SEARCH, params={"q": secret, "statut": "publie"})
    error(response, 403, "forbidden_filter")
    pg_client.get(SEARCH, params={"acces": "normal"})
    entries = pg_session.scalars(select(AuditLog).where(AuditLog.action == "search.filter_denied")).all()
    assert len(entries) == 2
    assert {tuple(e.details["filters"]) for e in entries} == {("statut",), ("acces",)}
    for entry in entries:
        assert entry.actor_id == student.id and entry.outcome == "denied"
        assert secret not in json.dumps(entry.details)


def test_staff_sees_everything_with_counts_and_filters(pg_client, pg_session):
    make_memory(pg_session, "Publié")
    make_memory(pg_session, "Brouillon", status=PublicationStatus.NEEDS_REVIEW)
    make_memory(pg_session, "Secret", access=AccessLevel.CONFIDENTIAL)
    login(pg_client, make_user(pg_session, ("admin_staff",)))
    body = pg_client.get(SEARCH).json()
    assert body["total"] == 3
    assert body["counts"] == {"a_verifier": 1, "publie": 2, "depublie": 0, "archive": 0, "total": 3}
    only = pg_client.get(SEARCH, params={"statut": "a_verifier"}).json()
    assert [i["theme"] for i in only["items"]] == ["Brouillon"]
    error(pg_client.get(SEARCH, params={"statut": "inconnu"}), 422, "bad_filter")


def test_references(pg_client, pg_session, student):
    make_program(pg_session, "SDIA", "Sciences des Données et Intelligence Artificielle")
    make_program(pg_session, "OLD", "Ancienne", active=False)
    make_memory(pg_session, "A", year=2024)
    make_memory(pg_session, "B", year=2025)
    make_memory(pg_session, "Secret", year=2099, access=AccessLevel.CONFIDENTIAL)
    body = pg_client.get("/api/v1/references").json()
    assert body == {
        "filieres": [{"code": "SDIA", "libelle": "Sciences des Données et Intelligence Artificielle", "affichage": "SDIA"}],
        "annees": [2025, 2024],
    }


def test_t04_then_t07_end_to_end(pg_client, pg_session):
    """Fiche à vérifier invisible → publiée et approuvée visible (T04) → embargo → invisible (T07)."""
    student = make_user(pg_session, ("student",))
    memory = make_memory(pg_session, "Étude du zircon", status=PublicationStatus.NEEDS_REVIEW)
    login(pg_client, student)
    assert pg_client.get(SEARCH, params={"q": "zircon"}).json()["total"] == 0

    pg_session.execute(update(Memory).where(Memory.id == memory.id).values(
        publication_status=PublicationStatus.PUBLISHED, review_status=ReviewStatus.APPROVED))
    pg_session.commit()
    assert pg_client.get(SEARCH, params={"q": "zircon"}).json()["total"] == 1

    pg_session.execute(update(Memory).where(Memory.id == memory.id).values(
        access_level=AccessLevel.EMBARGOED, embargo_until="2027-06-01"))
    pg_session.commit()
    assert pg_client.get(SEARCH, params={"q": "zircon"}).json()["total"] == 0


def test_openapi_documents_the_new_routes_and_keeps_the_existing_ones(pg_client):
    paths = pg_client.get("/openapi.json").json()["paths"]
    assert "get" in paths["/api/v1/memoires"] and "get" in paths["/api/v1/references"]
    for existing in ("/api/v1/auth/login", "/api/v1/auth/logout", "/api/v1/auth/me", "/api/v1/admin/roles", "/health/ready"):
        assert existing in paths
