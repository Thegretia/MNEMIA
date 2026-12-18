"""Contrôle et gel des découpages du jeu de détection (tâche J3 de DASSI)."""

from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import yaml

from commun.contrats import CLASSES_ZONES
from sous_axe_1_1_corpus.controles.verifier_anti_fuite import Rapport
from sous_axe_1_3_detection.controle_decoupages_detection import (
    ExportYolo,
    comparer_a_la_figee,
    empreinte_etiquettes,
    empreinte_liste,
    lire_export,
    verifier_appartenance,
    verifier_data_yaml,
    verifier_etiquettes,
    verifier_groupes_detection,
)
from sous_axe_1_3_detection.donnees_detection import Couverture, exporter_yolo, ligne_yolo

DEV = [f"MNM-00000{i}" for i in range(1, 7)]
TEST = {"MNM-000009", "MNM-000010"}
VALIDATION = ["MNM-000001", "MNM-000002"]
DECOUPAGE: dict[str, Any] = {
    "developpement": DEV,
    "validation_pli": 0,
    "entrainement": [i for i in DEV if i not in VALIDATION],
    "validation": VALIDATION,
}
GROUPES = {i: i for i in DEV} | {"MNM-000009": "MNM-000009", "MNM-000010": "MNM-000010"}
BOITES = [
    {"classe": "THEME", "x0": 100, "y0": 200, "x1": 900, "y1": 300},
    {"classe": "AUTEURS", "x0": 100, "y0": 400, "x1": 900, "y1": 480},
    {"classe": "ENCADRANTS", "x0": 100, "y0": 600, "x1": 900, "y1": 680},
    {"classe": "ANNEE", "x0": 600, "y0": 1200, "x1": 800, "y1": 1260},
]
ANNOTATIONS: dict[str, dict[str, Any]] = {i: {"largeur": 1000, "hauteur": 1400, "boites": BOITES, "label": "memoire"} for i in DEV}


def _ecrire_export(dossier: Path, avec_test_yaml: bool = False) -> None:
    for partie, ids in (("train", DECOUPAGE["entrainement"]), ("val", DECOUPAGE["validation"])):
        (dossier / "images" / partie).mkdir(parents=True)
        (dossier / "labels" / partie).mkdir(parents=True)
        for doc_id in ids:
            (dossier / "images" / partie / f"{doc_id}.png").write_bytes(b"x")
            lignes = [ligne_yolo(b, 1000, 1400) for b in BOITES]
            (dossier / "labels" / partie / f"{doc_id}.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    contenu: dict[str, Any] = {"path": str(dossier), "train": "images/train", "val": "images/val", "names": dict(enumerate(CLASSES_ZONES))}
    if avec_test_yaml:
        contenu["test"] = "images/test"
    (dossier / "data.yaml").write_text(yaml.safe_dump(contenu), encoding="utf-8")


def _controler(dossier: Path, groupes: dict[str, str] = GROUPES, decoupage: dict[str, Any] = DECOUPAGE) -> Rapport:
    rapport = Rapport()
    export = lire_export(dossier)
    verifier_appartenance(export, decoupage, set(DEV), TEST, rapport)
    verifier_groupes_detection(export, groupes, rapport)
    verifier_etiquettes(export, ANNOTATIONS, rapport)
    verifier_data_yaml(export, rapport)
    return rapport


def test_export_sain_valide(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    rapport = _controler(tmp_path)
    assert rapport.verdict == "VALIDE", rapport.erreurs
    assert rapport.mesures["images_train"] == 4 and rapport.mesures["images_val"] == 2


def test_document_present_dans_train_et_val(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "images" / "train" / "MNM-000001.png").write_bytes(b"x")
    assert any("partagent" in e for e in _controler(tmp_path).erreurs)


def test_document_du_test_dans_train(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "images" / "train" / "MNM-000009.png").write_bytes(b"x")
    assert any("du test" in e for e in _controler(tmp_path).erreurs)


def test_memoire_du_decoupage_sans_image(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "images" / "val" / "MNM-000002.png").unlink()
    assert any("sans image exportée" in e for e in _controler(tmp_path).erreurs)


def test_groupe_de_doublons_a_cheval_sur_train_et_val(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    groupes = GROUPES | {"MNM-000003": "MNM-000001"}
    assert any("à cheval" in e for e in _controler(tmp_path, groupes).erreurs)


def test_image_sans_etiquette(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "labels" / "train" / "MNM-000003.txt").unlink()
    assert any("sans étiquette" in e for e in _controler(tmp_path).erreurs)


def test_deux_boites_pour_une_classe(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    chemin = tmp_path / "labels" / "train" / "MNM-000003.txt"
    chemin.write_text(chemin.read_text(encoding="utf-8") + ligne_yolo(BOITES[0], 1000, 1400) + "\n", encoding="utf-8")
    assert any("plusieurs boîtes" in e for e in _controler(tmp_path).erreurs)


def test_ligne_hors_bornes(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "labels" / "val" / "MNM-000001.txt").write_text("0 1.5 0.5 0.2 0.1\n", encoding="utf-8")
    assert any("invalide" in e for e in _controler(tmp_path).erreurs)


def test_etiquette_differente_de_l_annotation(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    decalee = dict(BOITES[3], x0=300, x1=500)
    lignes = [ligne_yolo(b, 1000, 1400) for b in [*BOITES[:3], decalee]]
    (tmp_path / "labels" / "train" / "MNM-000004.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
    assert any("annotations.json" in e for e in _controler(tmp_path).erreurs)


def test_fond_qui_porte_un_identifiant_de_validation(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "images" / "train" / "bg_MNM-000001.png").write_bytes(b"x")
    assert any("bg_" in e for e in _controler(tmp_path).erreurs)


def test_fond_legitime_accepte_en_train(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    (tmp_path / "images" / "train" / "bg_facture_01.png").write_bytes(b"x")
    (tmp_path / "labels" / "train" / "bg_facture_01.txt").write_text("", encoding="utf-8")
    rapport = _controler(tmp_path)
    assert rapport.verdict == "VALIDE", rapport.erreurs
    assert rapport.mesures["fonds_train"] == 1


def test_data_yaml_avec_partie_test(tmp_path: Path) -> None:
    _ecrire_export(tmp_path, avec_test_yaml=True)
    assert any("partie test" in e for e in _controler(tmp_path).erreurs)


def test_empreintes_independantes_de_l_ordre() -> None:
    assert empreinte_liste(["b", "a"]) == empreinte_liste(["a", "b"])
    assert empreinte_etiquettes({"a": ["0 0.1 0.1 0.1 0.1"]}, ["a"]) != empreinte_etiquettes({"a": ["0 0.2 0.1 0.1 0.1"]}, ["a"])


def _figee(export: ExportYolo) -> dict[str, Any]:
    parties = {}
    for p in ("train", "val"):
        ids = sorted(export.images[p])
        parties[p] = {
            "documents": len(ids),
            "fonds": 0,
            "sha256_identifiants": empreinte_liste(ids),
            "sha256_etiquettes": empreinte_etiquettes(export.etiquettes[p], ids),
        }
    return {
        "pli_validation": 0,
        "graine_decoupage": 1,
        "classes": CLASSES_ZONES,
        "data_yaml_sha256": "h",
        "entrainement_yolo": {},
        "parties": parties,
    }


def test_comparaison_a_la_configuration_figee(tmp_path: Path) -> None:
    _ecrire_export(tmp_path)
    figee = _figee(lire_export(tmp_path))
    rapport = Rapport()
    comparer_a_la_figee(copy.deepcopy(figee), figee, rapport)
    assert rapport.verdict == "VALIDE"
    (tmp_path / "labels" / "val" / "MNM-000002.txt").write_text("0 0.5 0.5 0.1 0.1\n", encoding="utf-8")
    courante = _figee(lire_export(tmp_path))
    rapport = Rapport()
    comparer_a_la_figee(courante, figee, rapport)
    assert any("sha256_etiquettes" in e for e in rapport.erreurs)


def test_sortie_de_l_exporteur_du_depot_est_valide(tmp_path: Path) -> None:
    """Le contrôle accepte l'export réel de ``exporter_yolo`` (liens symboliques, data.yaml du dépôt)."""
    pages = tmp_path / "pages"
    pages.mkdir()
    couvertures = []
    for doc_id in DEV:
        image = pages / f"{doc_id}.png"
        image.write_bytes(b"x")
        pli = 0 if doc_id in VALIDATION else 1
        couvertures.append(Couverture(doc_id, image, 1000, 1400, "numerique", Path(), pli, BOITES))
    sortie = tmp_path / "yolo"
    exporter_yolo(couvertures, 0, sortie)
    rapport = _controler(sortie)
    assert rapport.verdict == "VALIDE", rapport.erreurs
    assert rapport.mesures["images_val"] == len(VALIDATION)


def test_noms_de_classes_canoniques_acceptes(tmp_path: Path) -> None:
    """``titre, auteurs…`` (export de contract_to_yolo.py) est la même liste que ``THEME, AUTEURS…``."""
    _ecrire_export(tmp_path)
    contenu = yaml.safe_load((tmp_path / "data.yaml").read_text(encoding="utf-8"))
    contenu["names"] = {0: "titre", 1: "auteurs", 2: "encadrants", 3: "annee"}
    (tmp_path / "data.yaml").write_text(yaml.safe_dump(contenu), encoding="utf-8")
    assert _controler(tmp_path).verdict == "VALIDE"
    contenu["names"] = {0: "auteurs", 1: "titre", 2: "encadrants", 3: "annee"}
    (tmp_path / "data.yaml").write_text(yaml.safe_dump(contenu), encoding="utf-8")
    assert any("classes" in e for e in _controler(tmp_path).erreurs)
