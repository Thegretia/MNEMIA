"""Comparaison de versions sur documents annotés : partage réglage et contrôle, exactitude, appariement. Noms fictifs."""

from __future__ import annotations

from typing import Any

from donnees_reelles.comparer_versions import comparer, repartir

CHAMPS = ["theme", "auteurs", "encadrants", "annee"]


def _annotation(i: int) -> dict[str, str]:
    return {
        "doc_id": f"D{i}",
        "theme": f"SUJET D’ESSAI {i}",
        "auteurs": "EXEMPLE Alpha",
        "encadrants": "Dr BETA Gamma",
        "annee": "2023-2024",
    }


def _sortie(i: int, theme: str) -> dict[str, Any]:
    valeurs = {"theme": theme, "auteurs": ["EXEMPLE Alpha"], "encadrants": ["BETA Gamma"], "annee": "2024"}
    return {"temps_cpu_s": 2.0, "nb_pages": 3, "extraction": {"doc_id": f"D{i}", "champs": {c: {"valeur": v} for c, v in valeurs.items()}}}


def test_moities_reproductibles_et_equilibrees() -> None:
    annotations = [_annotation(i) for i in range(20)]
    parties = repartir(annotations, {f"D{i}": "scan" for i in range(20)})
    assert parties == repartir(list(reversed(annotations)), {f"D{i}": "scan" for i in range(20)})
    assert sorted(parties.values()).count("reglage") == 10


def test_comparaison_appariee_sur_le_controle() -> None:
    annotations = [_annotation(i) for i in range(12)]
    parties = {f"D{i}": "controle" if i % 2 else "reglage" for i in range(12)}
    ancienne = {f"D{i}": _sortie(i, "") for i in range(12)}
    nouvelle = {f"D{i}": _sortie(i, f"SUJET D'ESSAI {i}") for i in range(11)}  # D11 manque : ses champs comptent comme faux.
    bilan = comparer(annotations, parties, {"ancienne": ancienne, "nouvelle": nouvelle}, CHAMPS)
    assert bilan["versions"]["ancienne"]["controle"]["champs_exacts"] == 0.75
    assert bilan["versions"]["nouvelle"]["reglage"]["champs_exacts"] == 1.0
    assert bilan["mcnemar_controle"]["nouvelle contre ancienne"]["champs_gagnes"] == 5
    assert bilan["mcnemar_controle"]["nouvelle contre ancienne"]["champs_perdus"] == 3
    assert bilan["versions"]["nouvelle"]["temps_cpu_s_par_page_lue"]["moyenne"] == 1.0
