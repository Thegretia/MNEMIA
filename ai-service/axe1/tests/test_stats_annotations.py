"""Statistiques et gel des annotations YOLO (TCHAKOENG), sur un petit jeu fabriqué."""

from __future__ import annotations

from pathlib import Path

import pytest

from commun.config import RACINE_AXE1
from commun.fichiers_json import lire_json
from sous_axe_1_3_detection.format_yolo import stats_annotations as sa

QUATRE = "0 0.5 0.4 0.6 0.1\n1 0.5 0.6 0.3 0.05\n2 0.5 0.75 0.6 0.08\n3 0.5 0.9 0.2 0.03\n"


@pytest.fixture
def jeu(tmp_path: Path) -> tuple[Path, Path]:
    images, labels = tmp_path / "images", tmp_path / "labels"
    images.mkdir()
    labels.mkdir()
    for nom, texte in (("MNM-350001", QUATRE), ("MNM-350002", QUATRE.splitlines()[0]), ("MNM-350003", "")):
        (images / f"{nom}.png").write_bytes(b"")
        (labels / f"{nom}.txt").write_text(texte)
    return images, labels


def test_agregats_sans_identifiant(jeu: tuple[Path, Path], tmp_path: Path) -> None:
    assert sa.main(["--images", str(jeu[0]), "--labels", str(jeu[1]), "--version", "vt", "--out", str(tmp_path / "s")]) == 0
    stats = lire_json(tmp_path / "s" / "annotations_vt_stats.json")
    assert stats["pages"] == 3 and stats["pages_sans_zone"] == 1 and stats["pages_par_nombre_de_zones"] == {"0": 1, "1": 1, "4": 1}
    assert stats["classes"]["theme"]["boites"] == 2 and stats["classes"]["annee"]["pages_sans_cette_zone"] == 2
    fiche = (tmp_path / "s" / "annotations_vt_gel.md").read_text()
    assert stats["empreinte_annotations"] in fiche and "MNM-" not in fiche


def test_empreinte_suit_le_contenu(jeu: tuple[Path, Path]) -> None:
    avant = sa.statistiques(*jeu, "a")["empreinte_annotations"]
    assert sa.statistiques(*jeu, "b")["empreinte_annotations"] == avant
    (jeu[1] / "MNM-350003.txt").write_text("3 0.5 0.9 0.2 0.03\n")
    assert sa.statistiques(*jeu, "a")["empreinte_annotations"] != avant


@pytest.mark.parametrize("texte", ["0 0.5 0.4 0.6 0.1\n0 0.5 0.6 0.3 0.05\n", "7 0.5 0.4 0.6 0.1\n", "0 0.9 0.4 0.6 0.1\n"])
def test_gel_refuse(jeu: tuple[Path, Path], tmp_path: Path, texte: str) -> None:
    (jeu[1] / "MNM-350002.txt").write_text(texte)
    (jeu[1] / "MNM-350003.txt").unlink()
    with pytest.raises(sa.GelRefuse) as refus:
        sa.statistiques(*jeu, "a")
    assert len(refus.value.erreurs) == 2
    assert sa.main(["--images", str(jeu[0]), "--labels", str(jeu[1]), "--version", "vt", "--out", str(tmp_path / "s")]) == 1
    assert not (tmp_path / "s").exists()


def test_livrable_v1_coherent() -> None:
    dossier = RACINE_AXE1 / "resultats" / "1_3_detection"
    stats, essai = lire_json(dossier / "annotations_v1_stats.json"), lire_json(dossier / "yolov8n_v1" / "run_info.json")
    assert stats["pages"] == essai["images_train"] + essai["images_val"] == 182
    assert essai["classes"] == sa.CLASSES
