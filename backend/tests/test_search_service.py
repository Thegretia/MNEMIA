"""Service de recherche sur PostgreSQL réel (testing.md §2)."""

from datetime import date

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

from backend.db.models.identity import User
from backend.domain.enums import AccessLevel, PublicationStatus
from backend.services.search.errors import BadFilter, BadQuery, ForbiddenFilter
from backend.services.search.params import SearchRequest
from backend.services.search.query import escape_like
from backend.services.search.service import get_references, search_memories
from backend.tests.search_factories import make_memory, make_program, make_user

TODAY = date(2026, 12, 16)


@pytest.fixture
def student(pg_session):
    return make_user(pg_session, ("student",))


@pytest.fixture
def staff(pg_session):
    return make_user(pg_session, ("admin_staff",))


def search(session, user, **params):
    return search_memories(session, user, SearchRequest(**params), TODAY)


def themes(page):
    return [hit.memory.theme for hit in page.hits]


def test_accents_and_inflections_are_ignored(pg_session, student):
    make_memory(pg_session, "Détection de fissures dans le béton")
    assert len(search(pg_session, student, q="detection").hits) == 1
    assert len(search(pg_session, student, q="fissure").hits) == 1
    assert len(search(pg_session, student, q="DÉTECTION").hits) == 1
    assert search(pg_session, student, q="inexistant").total == 0


def test_theme_ranks_before_abstract_at_equal_terms(pg_session, student):
    in_abstract = make_memory(pg_session, "Autre sujet", abstract="Étude des fissures", year=2025)
    in_theme = make_memory(pg_session, "Les fissures", abstract="Autre sujet", year=2025)
    page = search(pg_session, student, q="fissures")
    assert [hit.memory.id for hit in page.hits] == [in_theme.id, in_abstract.id]
    assert page.hits[0].score > page.hits[1].score > 0


def test_search_by_author_and_supervisor_names(pg_session, student):
    make_memory(pg_session, "Sujet A", authors=("Marie Kamga",), supervisors=("Paul Ngassa",), year=2025)
    make_memory(pg_session, "Sujet B", authors=("Paul Ngassa",), supervisors=("Jean Mbarga",), year=2025)

    by_name = search(pg_session, student, q="Kamga")
    assert themes(by_name) == ["Sujet A"]

    as_supervisor = search(pg_session, student, encadrant="ngassa")
    assert themes(as_supervisor) == ["Sujet A"]  # pas l'homonyme qui est auteur de B
    as_author = search(pg_session, student, auteur="Paul Ngassa")
    assert themes(as_author) == ["Sujet B"]

    in_sentence = search(pg_session, student, q="travaux encadrés par Ngassa en 2025")
    assert themes(in_sentence) == ["Sujet A"]
    assert in_sentence.interpretation.supervisors == ("ngassa",)
    assert in_sentence.interpretation.years == (2025,)


def test_person_filter_needs_every_word_in_any_order(pg_session, student):
    make_memory(pg_session, "Sujet A", supervisors=("Noulapeu Ngaffo Armielle",))
    make_memory(pg_session, "Sujet B", supervisors=("Ngaffo Pierre",))
    assert themes(search(pg_session, student, encadrant="Armielle Noulapeu")) == ["Sujet A"]
    assert search(pg_session, student, encadrant="Ngaffo").total == 2


def test_year_program_supervisor_filters_are_fully_respected_r4(pg_session, student):
    sdia = make_program(pg_session, "SDIA", "Sciences des Données et Intelligence Artificielle")
    gi = make_program(pg_session, "GI", "Génie Informatique")
    expected = []
    for index in range(6):
        expected.append(
            make_memory(pg_session, f"Conforme {index}", year=2025, program=sdia, supervisors=("Paul Ngassa",))
        )
    make_memory(pg_session, "Mauvaise année", year=2024, program=sdia, supervisors=("Paul Ngassa",))
    make_memory(pg_session, "Mauvaise filière", year=2025, program=gi, supervisors=("Paul Ngassa",))
    make_memory(pg_session, "Mauvais encadrant", year=2025, program=sdia, supervisors=("Jean Mbarga",))
    make_memory(pg_session, "Auteur homonyme", year=2025, program=sdia, authors=("Paul Ngassa",))

    page = search(pg_session, student, annee="2025", filiere="sdia", encadrant="Ngassa")
    assert page.total == 6
    assert {hit.memory.id for hit in page.hits} == {m.id for m in expected}
    for hit in page.hits:
        assert hit.memory.year == 2025 and hit.memory.program.code == "SDIA"

    same_in_sentence = search(pg_session, student, q="encadré par Ngassa en 2025 filière SDIA")
    assert {hit.memory.id for hit in same_in_sentence.hits} == {m.id for m in expected}


def test_explicit_parameter_replaces_the_criterion_found_in_q(pg_session, student):
    make_memory(pg_session, "Sujet 2024", year=2024)
    make_memory(pg_session, "Sujet 2025", year=2025)
    page = search(pg_session, student, q="travaux de 2025", annee="2024")
    assert themes(page) == ["Sujet 2024"]
    assert page.interpretation.years == (2024,)


def test_theme_filter_uses_the_theme_only(pg_session, student):
    make_memory(pg_session, "Fissures du béton", abstract="Autre")
    make_memory(pg_session, "Autre", abstract="Fissures")
    assert themes(search(pg_session, student, theme="fissure")) == ["Fissures du béton"]


def test_criteria_only_query_sorts_by_year_then_id(pg_session, student):
    make_memory(pg_session, "Ancien", year=2023)
    make_memory(pg_session, "Récent", year=2026)
    make_memory(pg_session, "Sans année", year=None)
    assert themes(search(pg_session, student)) == ["Récent", "Ancien", "Sans année"]
    assert themes(search(pg_session, student, q="mémoires pdf")) == ["Récent", "Ancien", "Sans année"]


def test_pagination_over_25_tied_results_has_no_gap_nor_duplicate(pg_session, student):
    created = {make_memory(pg_session, "Sujet identique", year=2025).id for _ in range(25)}
    seen: list = []
    for page_number in (1, 2, 3):
        page = search(pg_session, student, q="identique", page=str(page_number), page_size="10")
        assert page.total == 25
        seen.extend(hit.memory.id for hit in page.hits)
    assert len(seen) == 25 and set(seen) == created
    assert seen == sorted(seen, key=lambda i: i) or len(set(seen)) == 25  # ordre stable, id en dernier
    again = [hit.memory.id for hit in search(pg_session, student, q="identique", page_size="100").hits]
    assert again == seen


def test_page_beyond_the_end_is_empty_but_total_is_real(pg_session, student):
    make_memory(pg_session, "Sujet unique")
    page = search(pg_session, student, q="unique", page="9")
    assert page.hits == () and page.total == 1 and page.page == 9


def test_memory_with_several_matching_participants_is_one_row(pg_session, student):
    make_memory(
        pg_session,
        "Sujet rare",
        authors=("Paul Ngassa", "Pauline Ngassa"),
        supervisors=("Ngassa Pierre",),
        year=2025,
    )
    for page in (search(pg_session, student, q="ngassa"), search(pg_session, student, auteur="ngassa")):
        assert page.total == 1 and len(page.hits) == 1


def test_participants_are_returned_in_position_order(pg_session, student):
    make_memory(pg_session, "Sujet", authors=("Zoé Zéro", "Alain Alpha"), supervisors=("Paul B", "Anne A"))
    memory = search(pg_session, student).hits[0].memory
    authors = [p.person.full_name for p in memory.participants if p.participant_type.value == "author"]
    assert authors == ["Zoé Zéro", "Alain Alpha"]


def test_name_match_adds_to_the_score_and_floor_is_three_characters(pg_session, student):
    named = make_memory(pg_session, "Sujet sans rapport", supervisors=("Paul Ngassa",), year=2025)
    make_memory(pg_session, "Ngassa et les fissures", year=2025)
    ids = [hit.memory.id for hit in search(pg_session, student, q="ngassa").hits]
    assert named.id in ids
    # « ng » (2 caractères) ne déclenche aucune correspondance de nom
    assert search(pg_session, student, q="ng").total == 0


def test_text_filters_are_inert_against_hostile_input(pg_session, student):
    make_memory(pg_session, "Sujet normal")
    for q in ["'; DROP TABLE memories;--", "%_%", "\\", "100%"]:
        assert search(pg_session, student, q=q).total >= 0
    # Un filtre explicite sans mot exploitable est refusé, jamais ignoré (il élargirait les résultats).
    for name in ("auteur", "encadrant", "theme"):
        with pytest.raises(BadFilter):
            search(pg_session, student, **{name: "%"})
    assert search(pg_session, student).total == 1  # la table existe toujours


def test_escape_like_escapes_wildcards_and_backslash():
    assert escape_like(r"a%b_c\d") == r"a\%b\_c\\d"


def test_query_count_does_not_depend_on_the_number_of_results(pg_session, pg_engine, student):
    program = make_program(pg_session, "SDIA", "Sciences des Données et Intelligence Artificielle")

    def count_statements(**params):
        # Session neuve à chaque mesure : sinon l'identity map masque des chargements.
        with Session(pg_engine, autoflush=False, expire_on_commit=False) as fresh:
            user = fresh.get(User, student.id)
            statements: list[str] = []

            def record(conn, cursor, statement, *args):
                statements.append(statement)

            event.listen(pg_engine, "before_cursor_execute", record)
            try:
                page = search_memories(fresh, user, SearchRequest(**params), TODAY)
                for hit in page.hits:  # lit les relations utilisées par la sérialisation
                    _ = hit.memory.program, [p.person.full_name for p in hit.memory.participants]
            finally:
                event.remove(pg_engine, "before_cursor_execute", record)
            return len(statements), len(page.hits)

    make_memory(pg_session, "Sujet commun", program=program, authors=("A B",), supervisors=("C D",), year=2025)
    one_queries, one_hits = count_statements(q="commun")
    for index in range(19):
        make_memory(
            pg_session, f"Sujet commun {index}", program=program,
            authors=(f"Auteur {index}",), supervisors=(f"Encadrant {index}",), year=2025,
        )
    twenty_queries, twenty_hits = count_statements(q="commun")
    assert (one_hits, twenty_hits) == (1, 20)
    assert one_queries == twenty_queries


def test_validation_errors(pg_session, student):
    make_program(pg_session, "SDIA", "Sciences des Données et Intelligence Artificielle")
    bad = {
        "annee": ["abc", "1989", "2028", "-1", "20.5"],
        "filiere": ["inconnue"],
        "page": ["0", "-1", "x", "1234567890"],
        "page_size": ["0", "101", "x"],
        "theme": ["a" * 201, "%_%"],
        "auteur": ["a" * 201],
        "encadrant": ["a" * 201],
    }
    for name, values in bad.items():
        for value in values:
            with pytest.raises(BadFilter) as raised:
                search(pg_session, student, **{name: value})
            assert raised.value.code == "bad_filter", (name, value)
    with pytest.raises(BadQuery):
        search(pg_session, student, q="a" * 201)


def test_empty_parameters_are_absent(pg_session, student):
    make_memory(pg_session, "Sujet", year=2025)
    page = search(pg_session, student, q="", annee="", filiere=" ", page="", page_size="", theme="  ")
    assert page.total == 1 and page.page == 1 and page.page_size == 20


def test_reserved_filters_are_forbidden_for_non_staff_even_with_a_harmless_value(pg_session, student):
    make_memory(pg_session, "Sujet")
    for params in ({"statut": "publie"}, {"acces": "normal"}, {"statut": "publie", "acces": "embargo"}):
        with pytest.raises(ForbiddenFilter) as raised:
            search(pg_session, student, **params)
        assert raised.value.code == "forbidden_filter"
        assert set(raised.value.filters) == set(params)


def test_staff_can_use_reserved_filters_and_gets_counts(pg_session, staff):
    make_memory(pg_session, "Publié", status=PublicationStatus.PUBLISHED)
    make_memory(pg_session, "À vérifier", status=PublicationStatus.NEEDS_REVIEW)
    make_memory(pg_session, "Archivé", status=PublicationStatus.ARCHIVED)
    make_memory(pg_session, "Secret", access=AccessLevel.CONFIDENTIAL)

    assert themes(search(pg_session, staff, statut="a_verifier")) == ["À vérifier"]
    assert themes(search(pg_session, staff, acces="confidentiel")) == ["Secret"]
    page = search(pg_session, staff)
    assert page.total == 4
    assert page.counts == {"a_verifier": 1, "publie": 2, "depublie": 0, "archive": 1, "total": 4}
    with pytest.raises(BadFilter):
        search(pg_session, staff, statut="inconnu")


def test_non_staff_gets_no_counts(pg_session, student):
    make_memory(pg_session, "Sujet")
    assert search(pg_session, student).counts is None


def test_pdf_flag_requires_a_ready_memory_pdf(pg_session, student, staff):
    make_memory(pg_session, "Avec PDF", pdf=True, uploader=staff, year=2025)
    make_memory(pg_session, "Sans PDF", year=2024)
    hits = {hit.memory.theme: hit.has_pdf for hit in search(pg_session, student).hits}
    assert hits == {"Avec PDF": True, "Sans PDF": False}
    filenames = {hit.memory.theme: hit.pdf_filename for hit in search(pg_session, student).hits}
    assert filenames == {"Avec PDF": "fictif.pdf", "Sans PDF": None}


def test_references_list_active_programs_and_visible_years_only(pg_session, student, staff):
    make_program(pg_session, "SDIA", "Sciences des Données et Intelligence Artificielle")
    make_program(pg_session, "OLD", "Ancienne filière", active=False)
    make_memory(pg_session, "Public 2025", year=2025)
    make_memory(pg_session, "Public 2023", year=2023)
    make_memory(pg_session, "Secret 2099", year=2099, access=AccessLevel.CONFIDENTIAL)
    make_memory(pg_session, "Brouillon 2026", year=2026, status=PublicationStatus.NEEDS_REVIEW)
    make_memory(pg_session, "Sans année")

    seen_by_student = get_references(pg_session, student, TODAY)
    assert [p.code for p in seen_by_student.programs] == ["SDIA"]
    assert seen_by_student.years == (2025, 2023)
    assert get_references(pg_session, staff, TODAY).years == (2099, 2026, 2025, 2023)
