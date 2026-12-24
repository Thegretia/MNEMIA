"""Tests de la comparaison des sorties au jeu de démonstration."""

from __future__ import annotations

from integration_recette.comparer_demonstration import comparer


def _verite() -> list[dict]:
    return [
        {"doc_id": "MNM-300001", "label": "memoire", "champs": {"theme": "T", "auteurs": ["A B"], "encadrants": ["C D"], "annee": "2020"}},
        {"doc_id": "MNM-300002", "label": "autre", "champs": {"theme": "", "auteurs": [], "encadrants": [], "annee": ""}},
    ]


def test_compte_labels_et_champs() -> None:
    predictions = [
        {"doc_id": "MNM-300001", "classification": {"label_predit": "memoire"}},
        {"doc_id": "MNM-300002", "classification": {"label_predit": "memoire"}},
    ]
    extraction = [
        {
            "doc_id": "MNM-300001",
            "champs": {
                "theme": {"valeur": "T"},
                "auteurs": {"valeur": ["A B"]},
                "encadrants": {"valeur": ["X"]},
                "annee": {"valeur": "2020"},
            },
        }
    ]
    r = comparer(_verite(), predictions, extraction)
    assert (r["labels_corrects"], r["documents"]) == (1, 2)
    assert (r["champs_exacts"], r["champs"]) == (3, 4)


def test_document_absent_compte_comme_erreur() -> None:
    r = comparer(_verite(), [], [])
    assert r["labels_corrects"] == 0
    assert r["champs_exacts"] == 0
    assert r["par_document"][0]["predit"] == "absent"
