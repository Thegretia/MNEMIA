"""Classes des zones et règles de coordonnées YOLO (sous-axe 1.3, tâche J1 de TCHAKOENG DANDE Sosthène)."""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from commun.contrats import CLASSES_ZONES
from sous_axe_1_3_detection.format_yolo import regles_boites as rb
from sous_axe_1_3_detection.format_yolo.verifier_export import verifier

RACINE = Path(__file__).resolve().parents[1]


def noms_yaml(chemin: Path) -> list[str]:
    noms = yaml.safe_load(chemin.read_text(encoding="utf-8"))["names"]
    return [noms[i] for i in sorted(noms)] if isinstance(noms, dict) else list(noms)


def test_un_seul_ordre_de_classes_dans_le_depot() -> None:
    attendu = ["theme", "auteurs", "encadrants", "annee"]
    assert attendu == rb.CLASSES
    sources = {
        "contrat JSON": CLASSES_ZONES,
        "annotation/classes.txt": (RACINE / "sous_axe_1_1_corpus/annotation/config/classes.txt").read_text(encoding="utf-8").split(),
        "annotation/data.yaml": noms_yaml(RACINE / "sous_axe_1_1_corpus/annotation/config/data.yaml"),
        "yolo/data.yaml": noms_yaml(RACINE / "sous_axe_1_3_detection/yolo/data.yaml"),
        "lot_temoin/classes.yaml": noms_yaml(RACINE / "sous_axe_1_3_detection/format_yolo/lot_temoin/classes.yaml"),
    }
    for nom, classes in sources.items():
        assert [rb.nom_canonique(c) for c in classes] == attendu, nom


def test_conversion_aller_retour() -> None:
    xc, yc, w, h = rb.vers_yolo(100, 200, 600, 260, 1240, 1754)
    assert rb.depuis_yolo(xc, yc, w, h, 1240, 1754) == pytest.approx((100, 200, 600, 260), abs=0.01)
    assert rb.vers_yolo(600, 260, 100, 200, 1240, 1754) == (xc, yc, w, h), "coins inversés"
    assert rb.vers_yolo(-50, -10, 1300, 100, 1240, 1754)[0] == pytest.approx(0.5), "bornage à l'image"
    with pytest.raises(ValueError):
        rb.vers_yolo(1300, 10, 1400, 20, 1240, 1754)
    assert rb.formater_ligne(0, xc, yc, w, h).count(" ") == 4
    assert rb.avec_marge(100, 100, 200, 200, 1240, 1754) == (92.0, 92.0, 208.0, 208.0)


@pytest.mark.parametrize(
    ("ligne", "message"),
    [
        ("4 0.5 0.5 0.1 0.1", "classe inconnue"),
        ("0 0.5 0.5 0.1", "5 valeurs"),
        ("0 0.5 0.5 abc 0.1", "pas un nombre"),
        ("0 1.5 0.5 0.1 0.1", "hors de l'intervalle"),
        ("0 0.5 0.5 0 0.1", "nulle"),
        ("0 0.98 0.5 0.1 0.1", "dépasse"),
        ("0 0.5 0.5 0.003 0.1", "trop petite"),
    ],
)
def test_regles_de_ligne(ligne: str, message: str) -> None:
    erreurs, _ = rb.verifier_ligne(ligne)
    assert any(message in e for e in erreurs)


def test_une_boite_par_classe() -> None:
    assert rb.verifier_fichier(["0 0.5 0.2 0.6 0.05", "1 0.5 0.6 0.3 0.04", "", "3 0.5 0.9 0.2 0.02"]) == []
    erreurs = rb.verifier_fichier(["2 0.3 0.8 0.2 0.05", "2 0.7 0.8 0.2 0.05"])
    assert erreurs == ["ligne 2 : deux boîtes pour la classe encadrants"]


def test_lot_temoin_conforme() -> None:
    dossier = RACINE / "sous_axe_1_3_detection/format_yolo/lot_temoin"
    erreurs, stats = verifier(dossier / "images", dossier / "labels")
    assert erreurs == [] and sum(stats.values()) == 19
