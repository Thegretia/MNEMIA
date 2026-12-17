"""Persistance du catalogue (sous-axe 2.2) : champs manquants, états et participants multiples."""

from __future__ import annotations

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from backend.db import repositories as catalog
from backend.db.models.catalog import Memory, Person, Program
from backend.db.repositories import ParticipantInput
from backend.domain.enums import ParticipantType, PublicationStatus, ReviewStatus
from backend.domain.text import normalize_text
from backend.schemas.memory_review import MemoryCreate, ReviewDecision
from backend.services import memory_publication, memory_review
from backend.tests.search_factories import TEST_PASSWORD, make_user

AUTHOR, SUPERVISOR = ParticipantType.AUTHOR, ParticipantType.SUPERVISOR


def reload(session, memory) -> Memory:
    return catalog.get_memory(session, memory.id)


def test_empty_record_is_stored_without_invented_values(session):
    memory = catalog.create_memory(session, theme="   ", abstract="")
    session.commit()
    memory = reload(session, memory)
    assert (memory.theme, memory.abstract, memory.year, memory.program) == (None,) * 4
    assert memory.participants == []
    assert memory.publication_status == PublicationStatus.NEEDS_REVIEW
    assert memory.review_status == ReviewStatus.NOT_REVIEWED
    assert catalog.missing_fields(memory) == [
        "theme", "authors", "supervisors", "year", "program_code", "abstract",
    ]


def test_several_authors_and_supervisors_are_stored_separately_and_in_order(session):
    program = Program(code="SDIA", name="Science des données")
    session.add(program)
    memory = catalog.create_memory(
        session,
        theme=" Réseaux ",
        year=2025,
        program=catalog.get_program_by_code(session, "sdia") or program,
        authors=["NANA Éric", "Abena Rose", "  ", "nana  eric"],
        supervisors=["Dr Mbida", "NANA Éric"],
    )
    session.commit()
    memory = reload(session, memory)
    assert memory.theme == "Réseaux"
    assert catalog.participant_names(memory, AUTHOR) == ["NANA Éric", "Abena Rose"]
    assert catalog.participant_names(memory, SUPERVISOR) == ["Dr Mbida", "NANA Éric"]
    assert session.scalar(select(func.count()).select_from(Person)) == 3
    assert catalog.missing_fields(memory) == ["abstract"]


@pytest.mark.parametrize("name", ["NANA Jean-Paul", "N'Gassa Éric", "Dr. Œuvre Marie"])
def test_names_follow_the_search_contract(session, name):
    person = catalog.get_or_create_person(session, name)
    assert person.normalized_name == normalize_text(name)


def test_unreadable_name_is_refused(session):
    with pytest.raises(ValueError):
        catalog.get_or_create_person(session, " -- ")


def test_program_lookup_ignores_case(session):
    session.add(Program(code="SDIA", name="Science des données"))
    session.commit()
    assert catalog.get_program_by_code(session, " sdia ").code == "SDIA"
    assert catalog.get_program_by_code(session, "inconnue") is None


def test_update_keeps_untouched_fields_and_resets_the_review(session):
    reviewer = make_user(session, ("admin_staff",))
    memory = catalog.create_memory(session, theme="Thème", year=2024, authors=["Abena Rose"])
    memory.review_status = ReviewStatus.APPROVED
    memory.reviewed_by_id = reviewer.id
    memory.publication_status = PublicationStatus.UNPUBLISHED
    session.commit()

    catalog.update_memory(session, reload(session, memory), {"abstract": "Résumé"})
    session.commit()
    memory = reload(session, memory)
    assert (memory.theme, memory.year, memory.abstract) == ("Thème", 2024, "Résumé")
    assert catalog.participant_names(memory, AUTHOR) == ["Abena Rose"]
    assert memory.publication_status == PublicationStatus.UNPUBLISHED
    assert memory.review_status == ReviewStatus.NOT_REVIEWED
    assert memory.reviewed_by_id is None


def test_update_refuses_states_and_published_records(session):
    memory = catalog.create_memory(session, theme="Thème")
    with pytest.raises(ValueError, match="publication_status"):
        catalog.update_memory(session, memory, {"publication_status": PublicationStatus.PUBLISHED})
    memory.review_status = ReviewStatus.APPROVED
    memory.publication_status = PublicationStatus.PUBLISHED
    session.commit()
    with pytest.raises(ValueError, match="dépubliée"):
        catalog.update_memory(session, memory, {"theme": "Autre"})


def test_reordering_participants_keeps_the_text_read_on_the_cover(session):
    memory = catalog.create_memory(
        session,
        authors=[ParticipantInput("Abena Rose", "Par : ABENA Rose"), "Nana Éric"],
        supervisors=["Dr Mbida"],
    )
    session.commit()
    memory = reload(session, memory)
    catalog.update_memory(session, memory, {}, authors=["Nana Éric", "Abena Rose"])
    session.commit()
    memory = reload(session, memory)
    assert catalog.participant_names(memory, AUTHOR) == ["Nana Éric", "Abena Rose"]
    assert catalog.participant_names(memory, SUPERVISOR) == ["Dr Mbida"]
    texts = {p.person.full_name: p.source_text for p in memory.participants}
    assert texts["Abena Rose"] == "Par : ABENA Rose"


def test_list_filters_on_both_states(session):
    first = catalog.create_memory(session, theme="Un")
    second = catalog.create_memory(session, theme="Deux")
    second.review_status = ReviewStatus.APPROVED
    second.publication_status = PublicationStatus.UNPUBLISHED
    session.commit()
    to_review = catalog.list_memories(session, review_status=ReviewStatus.NOT_REVIEWED)
    unpublished = catalog.list_memories(session, publication_status=PublicationStatus.UNPUBLISHED)
    assert [m.id for m in to_review] == [first.id]
    assert [m.id for m in unpublished] == [second.id]
    assert len(catalog.list_memories(session, limit=1, offset=1)) == 1


def test_database_refuses_to_publish_without_theme(session):
    memory = catalog.create_memory(session)
    memory.review_status = ReviewStatus.APPROVED
    memory.publication_status = PublicationStatus.PUBLISHED
    with pytest.raises(IntegrityError):
        session.commit()


def test_missing_themes_are_not_duplicates(session):
    first = catalog.create_memory(session)
    catalog.create_memory(session)
    session.commit()
    assert memory_publication.list_duplicates(session, first.id) == []


def test_staff_api_completes_an_imported_record_without_theme(client, session):
    staff = make_user(session, ("admin_staff",))
    memory = catalog.create_memory(session, authors=["Abena Rose"])
    session.commit()
    login = client.post(
        "/api/v1/auth/login", json={"email": staff.email, "password": TEST_PASSWORD}
    )
    assert login.status_code == 200
    headers = {"X-CSRF-Token": client.cookies["mnemia_csrf"]}
    url = f"/api/v1/staff/memories/{memory.id}"

    record = client.get(url).json()
    assert record["theme"] is None
    assert "theme" in record["missing_fields"]

    refused = client.post(f"{url}/review", json={"status": "approved"}, headers=headers)
    assert refused.status_code == 422

    fixed = client.patch(url, json={"theme": "Thème lu à la main"}, headers=headers)
    assert fixed.status_code == 200
    assert "theme" not in fixed.json()["missing_fields"]
    assert client.post(f"{url}/review", json={"status": "approved"}, headers=headers).status_code == 200
    published = client.post(f"{url}/publish", json={}, headers=headers)
    assert published.json()["publication_status"] == "published"


# --- PostgreSQL ----------------------------------------------------------------------


def test_postgres_person_entered_by_staff_is_found_by_search(pg_client, pg_session):
    staff = make_user(pg_session, ("admin_staff",))
    payload = MemoryCreate(theme="Réseaux", authors=["NANA Jean-Paul"], supervisors=["N'Gassa Éric"])
    created = memory_review.create_memory(pg_session, staff, payload)
    memory_review.review_memory(
        pg_session, staff, created.id, ReviewDecision(status=ReviewStatus.APPROVED)
    )
    memory_publication.publish_memory(pg_session, staff, created.id, confirm_duplicate=False)
    incomplete = catalog.create_memory(pg_session)
    pg_session.commit()

    pg_client.post("/api/v1/auth/login", json={"email": staff.email, "password": TEST_PASSWORD})
    for params in ({"auteur": "Jean-Paul Nana"}, {"encadrant": "N'Gassa"}):
        items = pg_client.get("/api/v1/memoires", params=params).json()["items"]
        assert [item["id"] for item in items] == [str(created.id)]

    items = pg_client.get("/api/v1/memoires").json()["items"]
    assert {item["id"]: item["theme"] for item in items}[str(incomplete.id)] is None
