from datetime import timedelta
from uuid import UUID

import pytest
from sqlalchemy import select

from backend.db.models.audit import AuditLog
from backend.db.models.catalog import IndexedPassage
from backend.db.models.ingestion import DocumentSource
from backend.domain.enums import (
    AccessLevel,
    DocumentKind,
    DocumentStatus,
    PublicationStatus,
    ReviewStatus,
)
from backend.services.embeddings import HashingEmbeddingProvider
from backend.services.passage_indexing import index_memory
from backend.services.semantic_search import local_today
from backend.tests.semantic_helpers import (
    ADMIN_EMAIL,
    login,
    make_memory,
    make_user,
    seed_roles,
)

DIMENSIONS = 64
PROVIDER = HashingEmbeddingProvider(DIMENSIONS)
SEARCH = "/api/v1/search/semantic"


@pytest.fixture(autouse=True)
def hashing_provider(monkeypatch):
    monkeypatch.setenv("EMBEDDING_PROVIDER", "hashing")
    monkeypatch.setenv("EMBEDDING_HASHING_DIMENSIONS", str(DIMENSIONS))


@pytest.fixture
def catalogue(session):
    """Un mémoire par si indexés avec le même texte."""
    seed_roles(session)
    today = local_today()
    specs = {
        "normal": {},
        "confidentiel": {"access": AccessLevel.CONFIDENTIAL},
        "embargo_futur": {
            "access": AccessLevel.EMBARGOED,
            "embargo_until": today + timedelta(days=30),
        },
        "embargo_passe": {
            "access": AccessLevel.EMBARGOED,
            "embargo_until": today - timedelta(days=30),
        },
        "depublie": {"publication": PublicationStatus.UNPUBLISHED},
    }
    memories = {}
    for key, kwargs in specs.items():
        memory = make_memory(session, f"Irrigation {key}", **kwargs)
        # l'indexation exige approuvé + publié : on la fait avant de changer l'état
        original = memory.publication_status
        memory.publication_status = PublicationStatus.PUBLISHED
        memory.review_status = ReviewStatus.APPROVED
        index_memory(session, memory, [(7, "Irrigation goutte à goutte du cacao.")], PROVIDER)
        memory.publication_status = original
        session.commit()
        memories[key] = memory
    return memories


def search_ids(client, **params):
    response = client.get(SEARCH, params={"q": "irrigation du cacao", **params})
    assert response.status_code == 200, response.text
    return response.json(), {hit["memory_id"] for hit in response.json()["results"]}


def test_search_requires_authentication(client):
    assert client.get(SEARCH, params={"q": "irrigation"}).status_code == 401


def test_student_only_sees_normal_and_expired_embargo(client, session, catalogue):
    make_user(session, "etudiant@mnemia.org", "student")
    login(client, "etudiant@mnemia.org")

    body, ids = search_ids(client)

    assert ids == {str(catalogue["normal"].id), str(catalogue["embargo_passe"].id)}
    assert body["model_name"] == PROVIDER.model_name
    assert all(hit["page_number"] == 7 for hit in body["results"])


def test_staff_sees_confidential_and_embargoed_but_never_unpublished(client, session, catalogue):
    login(client, ADMIN_EMAIL)

    _, ids = search_ids(client)

    assert ids == {
        str(catalogue[key].id)
        for key in ("normal", "confidentiel", "embargo_futur", "embargo_passe")
    }


def test_unpublishing_after_indexing_hides_the_passages(client, session, catalogue):
    make_user(session, "etudiant@mnemia.org", "student")
    memory = catalogue["normal"]
    memory.publication_status = PublicationStatus.UNPUBLISHED
    session.commit()
    login(client, "etudiant@mnemia.org")

    _, ids = search_ids(client)

    assert str(memory.id) not in ids


def test_unapproved_memory_is_hidden_even_if_it_has_passages(client, session, catalogue):
    make_user(session, "etudiant@mnemia.org", "student")
    memory = catalogue["normal"]
    memory.publication_status = PublicationStatus.NEEDS_REVIEW
    memory.review_status = ReviewStatus.NEEDS_CORRECTION
    session.commit()
    login(client, "etudiant@mnemia.org")

    _, ids = search_ids(client)

    assert str(memory.id) not in ids


def test_ranking_prefers_the_closest_passage_and_respects_filters(client, session):
    seed_roles(session)
    a = make_memory(session, "Cacao", year=2023)
    b = make_memory(session, "Réseaux", year=2024)
    index_memory(session, a, [(2, "Irrigation du cacao en zone humide.")], PROVIDER)
    index_memory(session, b, [(9, "Réseaux de neurones convolutifs.")], PROVIDER)
    session.commit()
    make_user(session, "etudiant@mnemia.org", "student")
    login(client, "etudiant@mnemia.org")

    body, _ = search_ids(client)
    assert body["results"][0]["memory_id"] == str(a.id)
    assert body["results"][0]["score"] > body["results"][1]["score"]

    _, only_2024 = search_ids(client, year=2024)
    assert only_2024 == {str(b.id)}
    _, none = search_ids(client, min_score=0.99)
    assert none == set()


def test_limits_per_memory_and_total(client, session):
    seed_roles(session)
    memory = make_memory(session, "Cacao")
    other = make_memory(session, "Cacao bis")
    pages = [(n, f"Irrigation du cacao, page {n}.") for n in range(1, 6)]
    index_memory(session, memory, pages, PROVIDER)
    index_memory(session, other, pages, PROVIDER)
    session.commit()
    make_user(session, "etudiant@mnemia.org", "student")
    login(client, "etudiant@mnemia.org")

    body, _ = search_ids(client, max_per_memory=2)
    per_memory = [hit["memory_id"] for hit in body["results"]]
    assert len(per_memory) == 4 and all(per_memory.count(m) == 2 for m in set(per_memory))

    body, _ = search_ids(client, limit=3, max_per_memory=10)
    assert len(body["results"]) == 3


def test_invalid_parameters_are_rejected(client, session):
    seed_roles(session)
    login(client, ADMIN_EMAIL)
    assert client.get(SEARCH, params={"q": "a"}).status_code == 422
    assert client.get(SEARCH, params={"q": "irrigation", "limit": 500}).status_code == 422
    assert client.get(SEARCH, params={"q": "irrigation", "program_id": "pas-un-uuid"}).status_code == 422


def test_query_without_meaningful_tokens_returns_nothing(client, session, catalogue):
    login(client, ADMIN_EMAIL)
    response = client.get(SEARCH, params={"q": "?? !!"})
    assert response.status_code == 200
    assert response.json()["results"] == []


def test_a_passage_embedded_with_another_model_is_never_compared(client, session, catalogue):
    login(client, ADMIN_EMAIL)
    other = HashingEmbeddingProvider(32)
    memory = catalogue["normal"]
    session.query(IndexedPassage).filter_by(memory_id=memory.id).delete()
    session.commit()
    index_memory(session, memory, [(1, "Irrigation du cacao.")], other)
    session.commit()

    _, ids = search_ids(client)

    assert str(memory.id) not in ids


# --- Administration de l'index -------------------------------------------------------


def minimal_pdf(pages: list[str]) -> bytes:
    objects = [b"<< /Type /Catalog /Pages 2 0 R >>"]
    kids = " ".join(f"{4 + 2 * i} 0 R" for i in range(len(pages)))
    objects.append(f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for i, text in enumerate(pages):
        stream = f"BT /F1 12 Tf 72 720 Td ({text}) Tj ET".encode()
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {5 + 2 * i} 0 R >>".encode()
        )
        objects.append(
            b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream"
        )
    out = b"%PDF-1.4\n"
    offsets = []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return out


def attach_pdf(session, memory, user, storage_root, pages):
    key = f"{memory.id}.pdf"
    (storage_root / key).write_bytes(minimal_pdf(pages))
    document = DocumentSource(
        memory_id=memory.id,
        uploaded_by_id=user.id,
        original_filename="memoire.pdf",
        media_type="application/pdf",
        kind=DocumentKind.MEMORY_PDF,
        status=DocumentStatus.READY,
        size_bytes=1000,
        sha256="0" * 64,
        storage_key=key,
    )
    session.add(document)
    session.commit()
    return document


def test_students_cannot_manage_the_index(client, session):
    seed_roles(session)
    memory = make_memory(session, "Cacao")
    make_user(session, "etudiant@mnemia.org", "student")
    csrf = login(client, "etudiant@mnemia.org")

    url = f"{SEARCH}/index/{memory.id}"
    assert client.get(url).status_code == 403
    assert client.post(url, headers={"X-CSRF-Token": csrf}).status_code == 403
    assert client.request("DELETE", url, headers={"X-CSRF-Token": csrf}).status_code == 403


def test_reindex_requires_csrf_and_an_indexable_memory(client, session):
    seed_roles(session)
    draft = make_memory(
        session,
        "Brouillon",
        publication=PublicationStatus.NEEDS_REVIEW,
        review=ReviewStatus.NOT_REVIEWED,
    )
    csrf = login(client, ADMIN_EMAIL)

    url = f"{SEARCH}/index/{draft.id}"
    assert client.post(url).status_code == 403
    refused = client.post(url, headers={"X-CSRF-Token": csrf})
    assert refused.status_code == 409
    assert client.post(f"{SEARCH}/index/{UUID(int=0)}", headers={"X-CSRF-Token": csrf}).status_code == 404


def test_reindex_without_pdf_is_reported_cleanly(client, session):
    seed_roles(session)
    memory = make_memory(session, "Sans PDF")
    csrf = login(client, ADMIN_EMAIL)

    response = client.post(f"{SEARCH}/index/{memory.id}", headers={"X-CSRF-Token": csrf})

    assert response.status_code == 422
    assert "PDF" in response.json()["detail"]


def test_reindex_from_pdf_then_search_finds_the_right_page(client, session, settings, tmp_path):
    pytest.importorskip("pypdf")
    settings.storage_root = tmp_path
    seed_roles(session)
    admin = make_user(session, "staff@mnemia.org", "admin_staff")
    memory = make_memory(session, "Cacao")
    attach_pdf(
        session,
        memory,
        admin,
        tmp_path,
        ["Introduction generale du memoire.", "Irrigation du cacao par goutte a goutte."],
    )
    csrf = login(client, "staff@mnemia.org")

    indexed = client.post(f"{SEARCH}/index/{memory.id}", headers={"X-CSRF-Token": csrf})
    assert indexed.status_code == 200, indexed.text
    assert indexed.json()["passages"] == indexed.json()["embedded"] == 2

    top = client.get(SEARCH, params={"q": "irrigation du cacao"}).json()["results"][0]
    assert top["page_number"] == 2 and top["memory_id"] == str(memory.id)
    assert top["document_id"] is not None

    status = client.get(f"{SEARCH}/index/{memory.id}").json()
    assert (status["passages"], status["embedded"], status["indexable"]) == (2, 2, True)
    assert session.scalars(select(AuditLog.action)).all() == ["passages.reindex"]


def test_purge_empties_the_index(client, session, catalogue):
    csrf = login(client, ADMIN_EMAIL)
    memory = catalogue["normal"]

    assert client.request("DELETE", f"{SEARCH}/index/{memory.id}", headers={"X-CSRF-Token": csrf}).status_code == 204

    status = client.get(f"{SEARCH}/index/{memory.id}").json()
    assert status["passages"] == 0
    _, ids = search_ids(client)
    assert str(memory.id) not in ids
    assert "passages.purge" in session.scalars(select(AuditLog.action)).all()


def test_route_is_documented_in_swagger(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert "get" in paths[SEARCH]
    assert {"get", "post", "delete"} <= set(paths[f"{SEARCH}/index/{{memory_id}}"])
