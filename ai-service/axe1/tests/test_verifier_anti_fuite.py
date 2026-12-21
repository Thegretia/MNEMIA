"""Contrôle anti-fuite du découpage et du test scellé (tâche J2 de DASSI)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

from sous_axe_1_1_corpus.controles.verifier_anti_fuite import (
    Rapport,
    verifier_artefacts_publies,
    verifier_decoupage,
    verifier_groupes,
)

DEV = [f"MNM-00000{i}" for i in range(1, 9)]
TEST = {"MNM-000009", "MNM-000010"}
DECOUPAGE: dict[str, Any] = {
    "developpement": DEV,
    "plis": {i: k % 4 for k, i in enumerate(DEV)},
    "validation_pli": 0,
    "entrainement": [i for k, i in enumerate(DEV) if k % 4 != 0],
    "validation": [i for k, i in enumerate(DEV) if k % 4 == 0],
    "temporel": {"annee_coupure": 2021, "entrainement": DEV[:5], "validation": DEV[5:]},
}
# Chaque document est son propre groupe, sauf MNM-000002 et MNM-000006 (même pli 1) et le couple du test.
GROUPES = {i: i for i in DEV} | {"MNM-000006": "MNM-000002", "MNM-000009": "MNM-000009", "MNM-000010": "MNM-000009"}


def _rapport(decoupage=DECOUPAGE, groupes=GROUPES) -> Rapport:
    rapport = Rapport()
    verifier_decoupage(decoupage, rapport)
    verifier_groupes(groupes, decoupage, TEST, rapport)
    return rapport


def test_decoupage_sain_valide() -> None:
    rapport = _rapport()
    assert rapport.verdict == "VALIDE", rapport.erreurs
    assert rapport.mesures["entrainement"] == 6 and rapport.mesures["validation"] == 2


def test_document_a_la_fois_en_entrainement_et_validation() -> None:
    decoupage = copy.deepcopy(DECOUPAGE)
    decoupage["entrainement"].append(decoupage["validation"][0])
    assert any("partagent" in e for e in _rapport(decoupage).erreurs)


def test_doublon_a_cheval_sur_le_test() -> None:
    groupes = dict(GROUPES) | {"MNM-000001": "MNM-000009"}  # un document de dev dans le groupe du test
    erreurs = _rapport(groupes=groupes).erreurs
    assert any("test/développement" in e for e in erreurs)


def test_doublon_a_cheval_sur_deux_plis() -> None:
    groupes = dict(GROUPES) | {"MNM-000003": "MNM-000002"}  # pli 2 rejoint un groupe du pli 1
    erreurs = _rapport(groupes=groupes).erreurs
    assert any("plis" in e for e in erreurs)


def test_identifiant_du_test_dans_un_artefact(tmp_path: Path) -> None:
    (tmp_path / "propre.csv").write_text("doc_id,score\nMNM-000001,0.9\n", encoding="utf-8")
    rapport = Rapport()
    verifier_artefacts_publies([tmp_path], TEST, rapport)
    assert rapport.verdict == "VALIDE"
    (tmp_path / "fuite.json").write_text('{"doc_id": "MNM-000010"}', encoding="utf-8")
    verifier_artefacts_publies([tmp_path], TEST, rapport)
    assert any("fuite.json" in e and "MNM-000010" in e for e in rapport.erreurs)


def test_purge_des_caches_du_test(tmp_path: Path) -> None:
    from commun.config import Configuration
    from commun.fichiers_json import ecrire_json, lire_json
    from sous_axe_1_1_corpus.decoupage import purger_caches

    config = Configuration(brute={"chemins": {"caches": "caches"}}, racine_donnees=tmp_path)
    caches = tmp_path / "caches"
    caches.mkdir()
    ecrire_json(caches / "signatures_texte_couverture.json", {"MNM-000001": "memoire dev", "MNM-000010": "memoire test"})
    ecrire_json(caches / "complements_generation.json", {"MNM-000009": {}, "MNM-000002": {}})
    ecrire_json(
        caches / "doublons_injectes_verite.json",
        [{"doc_id": "MNM-000010", "source": "MNM-000009"}, {"doc_id": "MNM-000006", "source": "MNM-000002"}],
    )
    retirees = purger_caches(config, TEST)
    assert retirees == {"complements_generation.json": 1, "signatures_texte_couverture.json": 1, "doublons_injectes_verite.json": 1}
    assert list(lire_json(caches / "signatures_texte_couverture.json")) == ["MNM-000001"]
    rapport = Rapport()
    verifier_artefacts_publies([caches], TEST, rapport)
    assert rapport.verdict == "VALIDE"
