import pytest

from backend.domain.search_vocabulary import (
    NOISE_WORDS,
    STOP_WORDS,
    STRONG_WORDS,
    SUPERVISOR_TRIGGERS,
    AUTHOR_TRIGGERS,
    TITLE_WORDS,
    WEAK_WORDS,
)
from backend.domain.text import normalize_text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Cameroun", "cameroun"),
        ("cameroun", "cameroun"),
        ("CAMEROÛN", "cameroun"),
        ("l’UNESCO", "unesco"),
        ("l'unesco", "unesco"),
        ("d’Ngassa qu’il", "ngassa il"),
        ("Détection", "detection"),
        ("Cœur", "coeur"),
        ("Jean-Pierre", "jean pierre"),
        ("C++ et C#", "c++ et c#"),
        ("  plusieurs   espaces\t\net lignes ", "plusieurs espaces et lignes"),
        ("%_%", ""),
        ("'; DROP TABLE memories;--", "drop table memories"),
        ("", ""),
        ("   ", ""),
        ("ﬁssure", "fissure"),  # ligature normalisée par NFKC
    ],
)
def test_normalize_text(raw, expected):
    assert normalize_text(raw) == expected


def test_normalization_is_idempotent():
    for raw in ["Étude de l’UNESCO", "N'Gassa Jean-Pierre", "Cœur d'Alene", "C++"]:
        once = normalize_text(raw)
        assert normalize_text(once) == once


def test_elision_only_at_word_start():
    # « aujourd'hui » ne perd pas un « d' » en milieu de mot.
    assert normalize_text("aujourd'hui") == "aujourd hui"


def test_vocabulary_is_stored_in_normalized_form():
    groups = [STOP_WORDS, NOISE_WORDS, WEAK_WORDS, STRONG_WORDS, TITLE_WORDS]
    groups.append({word for trigger in SUPERVISOR_TRIGGERS + AUTHOR_TRIGGERS for word in trigger})
    for group in groups:
        for word in group:
            assert normalize_text(word) == word, word


def test_vocabulary_groups_do_not_overlap():
    assert not STOP_WORDS & NOISE_WORDS
    assert not STOP_WORDS & WEAK_WORDS
    assert not NOISE_WORDS & WEAK_WORDS
