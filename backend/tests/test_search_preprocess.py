import re
from datetime import date

import pytest

from backend.services.search.errors import BadQuery
from backend.services.search.preprocess import ProgramRef, prepare_query

TODAY = date(2026, 12, 16)
PROGRAMS = (
    ProgramRef("SDIA", "Sciences des Données et Intelligence Artificielle"),
    ProgramRef("GI", "Génie Informatique"),
)


def prepare(text, programs=PROGRAMS):
    return prepare_query(text, programs, TODAY)


def weights(result):
    return {keyword.text: keyword.weight for keyword in result.keywords}


def test_unesco_sentence_from_the_fiche():
    result = prepare("Étude de l’UNESCO sur la mortalité infantile dans le monde, rapport PDF")
    assert weights(result) == {
        "etude": 0.25,
        "unesco": 1.0,
        "mortalite": 1.0,
        "infantile": 1.0,
        "monde": 0.25,
        "rapport": 0.25,
    }
    assert [keyword.text for keyword in result.keywords] == [
        "etude", "unesco", "mortalite", "infantile", "monde", "rapport",
    ]
    assert result.ignored == ("pdf",)
    assert (result.years, result.program_codes, result.authors, result.supervisors) == ((), (), (), ())


def test_year_and_program_become_filters_and_keywords_stay():
    result = prepare("mémoires de 2025 sur la détection de fissures, filière SDIA")
    assert result.years == (2025,)
    assert result.program_codes == ("SDIA",)
    assert weights(result) == {"detection": 1.0, "fissures": 1.0}
    assert result.ignored == ("memoires", "filiere")


@pytest.mark.parametrize("text", ["Cameroun", "cameroun", "CAMEROÛN"])
def test_case_and_accents_do_not_change_the_result(text):
    assert prepare(text) == prepare("cameroun")
    assert weights(prepare(text)) == {"cameroun": 1.0}


def test_supervisor_trigger_and_year():
    result = prepare("travaux encadrés par Ngassa en 2024")
    assert result.supervisors == ("ngassa",)
    assert result.years == (2024,)
    assert result.keywords == ()
    assert result.ignored == ("travaux",)


def test_year_outside_the_valid_range_is_a_keyword():
    result = prepare("vision 2035")
    assert result.years == ()
    assert weights(result) == {"vision": 1.0, "2035": 1.0}


@pytest.mark.parametrize(("text", "year"), [("1989", False), ("1990", True), ("2027", True), ("2028", False)])
def test_year_bounds_follow_the_injected_date(text, year):
    result = prepare(text)
    assert (result.years == (int(text),)) is year
    assert (not result.keywords) is year


def test_several_years_are_kept_in_order_without_duplicates():
    assert prepare("2024 2025 2024").years == (2024, 2025)


@pytest.mark.parametrize("text", ["", "   ", "de la le", "\n\t "])
def test_empty_and_stop_word_only_queries_are_empty(text):
    assert prepare(text) == prepare("")
    result = prepare(text)
    assert result.keywords == () and result.years == () and result.program_codes == ()


def test_201_characters_are_rejected_and_200_accepted():
    prepare("a" * 200)
    with pytest.raises(BadQuery) as raised:
        prepare("a" * 201)
    assert raised.value.code == "bad_query"


@pytest.mark.parametrize("text", ["'; DROP TABLE memories;--", "%_%", "\\ \" ` ; -- /*"])
def test_hostile_input_is_inert_text(text):
    for keyword in prepare(text).keywords:
        assert re.fullmatch(r"[a-z0-9+#]+", keyword.text), keyword.text


def test_percent_and_underscore_only_query_is_empty():
    assert prepare("%_%").keywords == ()


def test_program_label_and_two_letter_code_rules():
    by_label = prepare("génie informatique et réseaux")
    assert by_label.program_codes == ("GI",)
    assert weights(by_label) == {"reseaux": 1.0}

    assert prepare("filière GI").program_codes == ("GI",)
    alone = prepare("gi")  # code de 2 caractères sans « filière » : mot-clé, pas filtre
    assert alone.program_codes == ()
    assert weights(alone) == {"gi": 1.0}


def test_program_code_matches_anywhere_when_longer_than_two_characters():
    assert prepare("sdia détection").program_codes == ("SDIA",)


def test_inactive_or_unknown_programs_are_not_recognized():
    result = prepare("filière SDIA", programs=())
    assert result.program_codes == ()
    assert weights(result) == {"sdia": 1.0}


def test_author_and_supervisor_in_one_sentence():
    result = prepare("écrit par Jean Dupont encadré par Ngassa en 2024 sur la détection")
    assert result.authors == ("jean dupont",)
    assert result.supervisors == ("ngassa",)
    assert result.years == (2024,)
    assert weights(result) == {"detection": 1.0}


def test_name_capture_stops_after_three_words_and_skips_titles():
    result = prepare("encadré par Dr Noulapeu Ngaffo Armielle détection")
    assert result.supervisors == ("noulapeu ngaffo armielle",)
    assert weights(result) == {"detection": 1.0}


def test_name_capture_stops_at_year_program_and_stop_word():
    assert prepare("dirigé par Ngassa 2024").supervisors == ("ngassa",)
    assert prepare("auteur Dupont SDIA").authors == ("dupont",)
    assert prepare("encadreur Ngassa sur fissures").supervisors == ("ngassa",)


def test_name_without_trigger_stays_a_keyword():
    result = prepare("Ngassa fissures")
    assert result.supervisors == () and result.authors == ()
    assert weights(result) == {"ngassa": 1.0, "fissures": 1.0}


def test_trigger_without_a_name_adds_nothing():
    result = prepare("travaux encadrés par")
    assert result.supervisors == () and result.keywords == ()


def test_duplicates_collapse_and_keep_the_highest_weight():
    result = prepare("fissures fissures étude étude")
    assert [keyword.text for keyword in result.keywords] == ["fissures", "etude"]
    assert weights(result)["etude"] == 0.25


def test_surplus_beyond_twelve_keywords_goes_to_ignored_and_weak_words_leave_first():
    words = [f"terme{n}" for n in range(1, 12)]
    result = prepare("étude " + " ".join(words) + " alpha beta gamma")
    kept = [keyword.text for keyword in result.keywords]
    assert len(kept) == 12
    # 14 mots pleins + 1 faible : le faible part d'abord, puis les derniers mots pleins.
    assert kept == words + ["alpha"]
    assert result.ignored == ("etude", "beta", "gamma")


def test_preprocessing_is_pure_and_deterministic():
    text = "mémoires de 2025 sur la détection de fissures, filière SDIA"
    assert prepare(text) == prepare(text)
