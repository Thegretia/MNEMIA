"""Jeu de démonstration : plage d'identifiants réservée, mélange des classes, vérité terrain."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from commun.corpus import PLAGE_DEMO
from integration_recette.jeu_demonstration import NOM_VERITE, generer, plan_demonstration


def test_plan_alterne_classes_et_types() -> None:
    plan = plan_demonstration(4)
    assert plan == [("memoire", False), ("autre", False), ("memoire", True), ("autre", True)]
    with pytest.raises(ValueError):
        plan_demonstration(0)


def test_generation_reproductible(tmp_path: Path) -> None:
    verite = generer(tmp_path / "a", 2)
    assert [d["doc_id"] for d in verite] == [f"MNM-{PLAGE_DEMO[0]:06d}", f"MNM-{PLAGE_DEMO[0] + 1:06d}"]
    assert sorted(p.name for p in (tmp_path / "a").glob("*.pdf")) == ["MNM-300001.pdf", "MNM-300002.pdf"]
    memoire, autre = verite
    assert memoire["label"] == "memoire" and memoire["champs"]["theme"] and memoire["champs"]["annee"].isdigit()
    assert autre["label"] == "autre" and autre["champs"]["theme"] == "" and autre["champs"]["auteurs"] == []
    relu = json.loads((tmp_path / "a" / NOM_VERITE).read_text(encoding="utf-8"))
    assert relu["synthetique"] is True and relu["documents"] == verite
    assert generer(tmp_path / "b", 2) == verite
