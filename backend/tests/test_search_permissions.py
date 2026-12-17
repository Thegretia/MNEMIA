"""Droits de bout en bout du service de recherche : R5, R6, R7, T07 (partie recherche)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import update

from backend.db.models.catalog import Memory
from backend.domain.enums import AccessLevel, PublicationStatus
from backend.services.search.params import SearchRequest
from backend.services.search.service import get_references, search_memories
from backend.tests.search_factories import make_memory, make_user
from backend.tests.test_search_visibility import (
    MEMORY_KINDS,
    NON_STAFF_SEES,
    STAFF_SEES,
    STAFF_USERS,
    TODAY,
    USER_KINDS,
    WORD,
)

SECRET_PERSON = "Pr Encadrant Fictif"


@pytest.fixture
def catalogue(pg_session):
    ids = {}
    for number, (kind, options) in enumerate(MEMORY_KINDS.items()):
        supervisors = (SECRET_PERSON,) if kind == "confidential" else ()
        memory = make_memory(
            pg_session,
            f"Étude du {WORD} ({kind})",
            year=2000 + number,  # une année distincte par fiche : fuite détectable via /references
            supervisors=supervisors,
            **options,
        )
        ids[memory.id] = kind
    return ids


def build_user(session, user_kind):
    options = dict(USER_KINDS[user_kind])
    return make_user(session, **options)


def seen(page, catalogue):
    return [catalogue[hit.memory.id] for hit in page.hits]


@pytest.mark.parametrize("user_kind", USER_KINDS)
def test_search_returns_exactly_the_authorized_set(pg_session, catalogue, user_kind):
    user = build_user(pg_session, user_kind)
    expected = STAFF_SEES if user_kind in STAFF_USERS else NON_STAFF_SEES

    page = search_memories(pg_session, user, SearchRequest(q=WORD, page_size="100"), TODAY)

    assert set(seen(page, catalogue)) == expected
    assert len(page.hits) == page.total == len(expected)  # total ne révèle rien de plus


@pytest.mark.parametrize("user_kind", USER_KINDS)
def test_references_and_counts_reveal_nothing_unauthorized(pg_session, catalogue, user_kind):
    user = build_user(pg_session, user_kind)
    staff = user_kind in STAFF_USERS
    expected_kinds = STAFF_SEES if staff else NON_STAFF_SEES
    year_of = {kind: 2000 + number for number, kind in enumerate(MEMORY_KINDS)}

    references = get_references(pg_session, user, TODAY)
    assert set(references.years) == {year_of[kind] for kind in expected_kinds}

    page = search_memories(pg_session, user, SearchRequest(), TODAY)
    assert (page.counts is not None) is staff
    if staff:
        assert page.counts["total"] == len(MEMORY_KINDS)


@pytest.mark.parametrize("user_kind", [kind for kind in USER_KINDS if kind not in STAFF_USERS])
def test_non_staff_cannot_reach_hidden_memories_by_any_filter(pg_session, catalogue, user_kind):
    user = build_user(pg_session, user_kind)
    hidden_years = {2000 + n for n, kind in enumerate(MEMORY_KINDS) if kind not in NON_STAFF_SEES}
    for year in sorted(hidden_years):
        assert search_memories(pg_session, user, SearchRequest(annee=str(year)), TODAY).total == 0
    # Le nom d'un encadrant de fiche confidentielle ne la fait pas remonter, ni par q ni par filtre.
    by_name = search_memories(pg_session, user, SearchRequest(q=SECRET_PERSON), TODAY)
    by_filter = search_memories(pg_session, user, SearchRequest(encadrant=SECRET_PERSON), TODAY)
    assert by_name.total == by_filter.total == 0
    assert by_name.interpretation.keywords != ()  # l'interprétation ne reprend que la saisie de l'appelant
    hidden_ids = {i for i, kind in catalogue.items() if kind not in NON_STAFF_SEES}
    for kind in (k for k in MEMORY_KINDS if k not in NON_STAFF_SEES):
        # Les mots propres à la fiche cachée (« confidential », « embargo future »...) ramènent
        # d'autres fiches visibles (le mot commun « zircon » ou « embargo »), jamais la fiche cachée.
        page = search_memories(
            pg_session, user, SearchRequest(q=f"{WORD} {kind.replace('_', ' ')}", page_size="100"), TODAY
        )
        returned = {hit.memory.id for hit in page.hits}
        assert returned, kind  # la recherche n'est pas vide : l'assertion suivante n'est pas vacue
        assert not returned & hidden_ids, kind


def test_unpublishing_makes_a_memory_disappear_immediately_r7(pg_session):
    student = make_user(pg_session, ("student",))
    memory = make_memory(pg_session, f"Étude du {WORD}")
    request = SearchRequest(q=WORD)
    assert search_memories(pg_session, student, request, TODAY).total == 1

    pg_session.execute(
        update(Memory).where(Memory.id == memory.id).values(publication_status=PublicationStatus.UNPUBLISHED)
    )
    pg_session.commit()
    assert search_memories(pg_session, student, request, TODAY).total == 0


def test_putting_a_memory_under_embargo_hides_it_t07(pg_session):
    student = make_user(pg_session, ("student",))
    memory = make_memory(pg_session, f"Étude du {WORD}")
    request = SearchRequest(q=WORD)
    assert search_memories(pg_session, student, request, TODAY).total == 1

    pg_session.execute(
        update(Memory)
        .where(Memory.id == memory.id)
        .values(access_level=AccessLevel.EMBARGOED, embargo_until=TODAY + timedelta(days=90))
    )
    pg_session.commit()
    assert search_memories(pg_session, student, request, TODAY).total == 0
    # ... et réapparaît le lendemain de la date d'embargo.
    after = date(2027, 3, 18)
    assert search_memories(pg_session, student, request, after).total == 1


def test_staff_keeps_seeing_a_memory_after_unpublishing(pg_session):
    staff = make_user(pg_session, ("admin_staff",))
    make_memory(pg_session, f"Étude du {WORD}", status=PublicationStatus.UNPUBLISHED)
    assert search_memories(pg_session, staff, SearchRequest(q=WORD), TODAY).total == 1
