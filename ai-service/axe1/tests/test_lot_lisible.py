import csv
from collections.abc import Mapping, Sequence
from pathlib import Path

import pytest

from sous_axe_1_1_corpus.lot_lisible import construire_lot, lire_cer, statut_page


def test_statut_page_aux_bornes() -> None:
    assert statut_page(0.10, 0.10) == "exploitable"
    assert statut_page(0.11, 0.10) == "non_exploitable"
    assert statut_page(None, 0.10) == "non_evalue"


def _ecrire(chemin: Path, lignes: Sequence[Mapping[str, object]]) -> None:
    with chemin.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=list(lignes[0]))
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def _dossiers(tmp_path: Path, doublon: bool = False) -> tuple[Path, Path]:
    d11, d14 = tmp_path / "11", tmp_path / "14"
    d11.mkdir()
    d14.mkdir()
    (d14 / "pretraitement_decision.json").write_text('{"retenue": "fond"}', encoding="utf-8")
    _ecrire(
        d11 / "lisibilite_scans.csv",
        [{"doc_id": f"MNM-00000{i}", "page": 1, "nettete": 1, "contraste": 1, "inclinaison_estimee": 0} for i in (1, 2, 3)],
    )
    exploration = [
        {"doc_id": "MNM-000001", "page": 1, "variante": "aucun", "cer": 0.4},
        {"doc_id": "MNM-000001", "page": 1, "variante": "fond", "cer": 0.02},
        {"doc_id": "MNM-000002", "page": 1, "variante": "fond", "cer": 0.3},
    ]
    confirmation = [{"doc_id": "MNM-000001" if doublon else "MNM-000009", "page": 1, "variante": "fond", "cer": 0.0}]
    _ecrire(d14 / "pretraitement_exploration_par_page.csv", exploration)
    _ecrire(d14 / "pretraitement_confirmation_par_page.csv", confirmation)
    return d11, d14


def test_construire_lot_classe_les_pages(tmp_path: Path) -> None:
    d11, d14 = _dossiers(tmp_path)
    lignes, retenue = construire_lot(d11, d14, 0.10)
    statuts = {ligne["doc_id"]: ligne["statut"] for ligne in lignes}
    assert retenue == "fond"
    assert statuts == {"MNM-000001": "exploitable", "MNM-000002": "non_exploitable", "MNM-000003": "non_evalue"}


def test_page_dans_deux_echantillons_est_refusee(tmp_path: Path) -> None:
    d11, d14 = _dossiers(tmp_path, doublon=True)
    with pytest.raises(ValueError):
        construire_lot(d11, d14, 0.10)


def test_lire_cer_ignore_les_autres_variantes(tmp_path: Path) -> None:
    chemin = tmp_path / "x.csv"
    _ecrire(chemin, [{"doc_id": "MNM-000001", "page": 1, "variante": "otsu", "cer": 0.9}])
    assert lire_cer(chemin, "fond") == {}


def test_mesure_complete_ne_remplace_pas_les_echantillons(tmp_path: Path) -> None:
    d11, d14 = _dossiers(tmp_path)
    _ecrire(
        d11 / "cer_scans_developpement.csv",
        [
            {"doc_id": "MNM-000001", "page": 1, "variante": "fond", "cer": 0.9},
            {"doc_id": "MNM-000003", "page": 1, "variante": "aucun", "cer": 0.2},
            {"doc_id": "MNM-000003", "page": 1, "variante": "fond", "cer": 0.05},
        ],
    )
    lignes, _ = construire_lot(d11, d14, 0.10)
    par_doc = {ligne["doc_id"]: ligne for ligne in lignes}
    assert par_doc["MNM-000001"]["statut"] == "exploitable" and par_doc["MNM-000001"]["echantillon"] == "exploration"
    assert par_doc["MNM-000003"]["statut"] == "exploitable" and par_doc["MNM-000003"]["echantillon"] == "complet"
