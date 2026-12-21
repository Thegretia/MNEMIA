"""Contrôle de cohérence images / labels YOLO (sous-axe 1.3, auteur :MENEHENOUE Cyrielle)."""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from commun.fichiers_json import ecrire_json
from sous_axe_1_3_detection.format_yolo.controle_coherence_dataset import controler, main

LABEL_VALIDE = (
    "0 0.500000 0.200000 0.600000 0.100000\n"
    "1 0.500000 0.400000 0.500000 0.080000\n"
    "2 0.500000 0.600000 0.500000 0.080000\n"
    "3 0.800000 0.900000 0.100000 0.040000\n"
)


def creer_page(racine: Path, split: str, nom: str, label: str = LABEL_VALIDE, taille: tuple[int, int] = (1240, 1754)) -> None:
    (racine / "images" / split).mkdir(parents=True, exist_ok=True)
    (racine / "labels" / split).mkdir(parents=True, exist_ok=True)
    Image.new("RGB", taille, "white").save(racine / "images" / split / f"{nom}.png")
    (racine / "labels" / split / f"{nom}.txt").write_text(label, encoding="utf-8")


def lancer(racine: Path, documents: Path | None = None) -> dict:
    return controler(racine / "images", racine / "labels", documents)


def test_dataset_conforme(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001")
    creer_page(tmp_path, "validation", "MNM-000002")
    bilan = lancer(tmp_path)
    assert bilan["statut"] == "conforme"
    assert bilan["boites_par_classe"] == {"theme": 2, "auteurs": 2, "encadrants": 2, "annee": 2}
    assert bilan["dimensions"] == {"1240x1754": 2}


def test_image_et_label_orphelins(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001")
    (tmp_path / "labels" / "train" / "MNM-000001.txt").unlink()
    creer_page(tmp_path, "train", "MNM-000002")
    (tmp_path / "images" / "train" / "MNM-000002.png").unlink()
    bilan = lancer(tmp_path)
    assert bilan["erreurs"]["image_sans_label"] == ["train/MNM-000001"]
    assert bilan["erreurs"]["label_sans_image"] == ["train/MNM-000002"]


def test_fuite_entre_splits(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001")
    creer_page(tmp_path, "validation", "MNM-000001")
    assert "fuite_entre_splits" in lancer(tmp_path)["erreurs"]


def test_regles_de_boites_reprises(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001", label="4 0.5 0.5 0.2 0.1\n0 0.99 0.5 0.4 0.1\n")
    messages = lancer(tmp_path)["erreurs"]["regle_boites"]
    assert any("classe inconnue" in m for m in messages)
    assert any("dépasse" in m for m in messages)


def test_page_paysage_et_identifiant_invalide(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001", taille=(1754, 1240))
    creer_page(tmp_path, "train", "page_12")
    erreurs = lancer(tmp_path)["erreurs"]
    assert erreurs["page_paysage"] == ["train/MNM-000001 : 1754x1240"]
    assert erreurs["identifiant_hors_convention"] == ["train/page_12"]


def test_seule_la_nomenclature_mnm_est_admise(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001_p2")
    creer_page(tmp_path, "train", "DOC-0123456789abcdef")
    creer_page(tmp_path, "train", "SYN-MEM-0001")
    erreurs = lancer(tmp_path)["erreurs"]
    assert erreurs["identifiant_hors_convention"] == ["train/DOC-0123456789abcdef", "train/SYN-MEM-0001"]


def test_accord_avec_documents_json(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001")
    creer_page(tmp_path, "train", "MNM-000002", label="")
    creer_page(tmp_path, "train", "MNM-000003", label="")
    creer_page(tmp_path, "train", "MNM-000009")
    documents = tmp_path / "documents.json"
    ecrire_json(
        documents,
        {
            "documents": [
                {"doc_id": "MNM-000001", "label": "autre"},
                {"doc_id": "MNM-000002", "label": "memoire"},
                {"doc_id": "MNM-000003", "label": "autre"},
            ]
        },
    )
    erreurs = lancer(tmp_path, documents)["erreurs"]
    assert erreurs["autre_avec_boites"] == ["train/MNM-000001"]
    assert erreurs["memoire_avec_label_vide"] == ["train/MNM-000002"]
    assert erreurs["identifiant_absent_de_documents_json"] == ["train/MNM-000009"]


def test_ligne_de_commande_ecrit_le_bilan(tmp_path: Path) -> None:
    creer_page(tmp_path, "train", "MNM-000001")
    sortie = tmp_path / "bilan.json"
    code = main(["--images", str(tmp_path / "images"), "--labels", str(tmp_path / "labels"), "--sortie", str(sortie)])
    assert code == 0
    assert sortie.exists()
