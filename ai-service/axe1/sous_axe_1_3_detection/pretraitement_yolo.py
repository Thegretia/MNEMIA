"""Variantes de prétraitement d'image pour l'entraînement et l'inférence de YOLOv8n (sous-axe 1.3).

Principe : les variantes sont **photométriques** (contraste, fond, niveaux de gris). Elles gardent la
taille de l'image, donc les boîtes et les étiquettes YOLO restent exactement valables. Le
redimensionnement à ``imgsz`` (letterbox, ratio conservé) est fait par Ultralytics ; on ne le refait pas.

Chaque variante prend et renvoie une image RGB ``uint8`` de même forme (H, W, 3).

    aucun               référence (aucune transformation)
    gris_autocontraste  niveaux de gris, étirement des percentiles 1 à 99 %
    clahe               niveaux de gris, égalisation locale du contraste (CLAHE)
    fond                division par le fond estimé (supprime ombres et dérive de lumière)
    fond_clahe          fond, puis CLAHE
    otsu                binarisation d'Otsu : à tester seulement, risque de perdre les traits fins

Règle : la **même** variante sert à l'entraînement, à la validation et à l'inférence (``Detecteur``).
Le jeu scellé n'est jamais traité ici : ``deriver_jeu_yolo`` refuse tout autre jeu que train et val.

Jeu YOLO dérivé (les étiquettes sont copiées telles quelles) :

    python -m sous_axe_1_3_detection.pretraitement_yolo --data <data_yolo> --variante clahe --out <data_yolo_clahe>
"""

from __future__ import annotations

import argparse
import shutil
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np
import yaml

from commun.pretraitement_image import normaliser_fond

JEUX_AUTORISES = ("train", "val")
EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".tif", ".tiff", ".webp")
CLAHE_LIMITE = 2.0
CLAHE_GRILLE = (8, 8)
PERCENTILES = (1.0, 99.0)


def _en_gris(rgb: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)


def _en_rgb(gris: np.ndarray) -> np.ndarray:
    return cv2.cvtColor(gris, cv2.COLOR_GRAY2RGB)


def aucun(rgb: np.ndarray) -> np.ndarray:
    return rgb


def gris_autocontraste(rgb: np.ndarray) -> np.ndarray:
    gris = _en_gris(rgb)
    bas, haut = np.percentile(gris, PERCENTILES)
    if haut - bas < 1:  # page unie : rien à étirer
        return _en_rgb(gris)
    etire = np.clip((gris.astype(np.float32) - bas) * (255.0 / (haut - bas)), 0, 255)
    return _en_rgb(etire.astype(np.uint8))


def clahe(rgb: np.ndarray) -> np.ndarray:
    egaliseur = cv2.createCLAHE(clipLimit=CLAHE_LIMITE, tileGridSize=CLAHE_GRILLE)
    return _en_rgb(egaliseur.apply(_en_gris(rgb)))


def fond(rgb: np.ndarray) -> np.ndarray:
    return _en_rgb(normaliser_fond(_en_gris(rgb)))


def fond_clahe(rgb: np.ndarray) -> np.ndarray:
    egaliseur = cv2.createCLAHE(clipLimit=CLAHE_LIMITE, tileGridSize=CLAHE_GRILLE)
    return _en_rgb(egaliseur.apply(normaliser_fond(_en_gris(rgb))))


def otsu(rgb: np.ndarray) -> np.ndarray:
    _, binaire = cv2.threshold(_en_gris(rgb), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return _en_rgb(binaire)


VARIANTES: dict[str, Callable[[np.ndarray], np.ndarray]] = {
    "aucun": aucun,
    "gris_autocontraste": gris_autocontraste,
    "clahe": clahe,
    "fond": fond,
    "fond_clahe": fond_clahe,
    "otsu": otsu,
}


def appliquer(rgb: np.ndarray, variante: str) -> np.ndarray:
    """Applique une variante à une image RGB uint8 (H, W, 3) ; la taille est conservée."""
    if variante not in VARIANTES:
        raise ValueError(f"variante inconnue « {variante} » ; choix : {', '.join(VARIANTES)}")
    if rgb.ndim != 3 or rgb.shape[2] != 3 or rgb.dtype != np.uint8:
        raise ValueError(f"image RGB uint8 (H, W, 3) attendue, reçu {rgb.shape} {rgb.dtype}")
    sortie = VARIANTES[variante](rgb)
    assert sortie.shape == rgb.shape and sortie.dtype == np.uint8
    return sortie


def _ecrire(chemin: Path, rgb: np.ndarray) -> None:
    if not cv2.imwrite(str(chemin), cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)):
        raise OSError(f"écriture impossible : {chemin}")


def deriver_jeu_yolo(data: Path, variante: str, out: Path, jeux=JEUX_AUTORISES) -> dict:
    """Copie un jeu YOLO en appliquant ``variante`` aux images ; les étiquettes sont copiées telles quelles.

    Seuls ``train`` et ``val`` sont acceptés. Renvoie le nombre d'images par jeu et les images illisibles.
    """
    if variante not in VARIANTES:
        raise ValueError(f"variante inconnue « {variante} » ; choix : {', '.join(VARIANTES)}")
    interdits = [j for j in jeux if j not in JEUX_AUTORISES]
    if interdits:
        raise ValueError(f"jeu(x) non autorisé(s) : {interdits} (le test scellé n'est jamais traité)")
    if out.resolve() == data.resolve():
        raise ValueError("la sortie doit être un autre dossier que le jeu source")

    bilan: dict = {"variante": variante, "images": {}, "illisibles": [], "etiquettes_sans_image": []}
    for jeu in jeux:
        src_images, src_labels = data / "images" / jeu, data / "labels" / jeu
        if not src_images.is_dir():
            continue
        dst_images, dst_labels = out / "images" / jeu, out / "labels" / jeu
        dst_images.mkdir(parents=True, exist_ok=True)
        dst_labels.mkdir(parents=True, exist_ok=True)
        n = 0
        for image in sorted(p for p in src_images.iterdir() if p.suffix.lower() in EXTENSIONS):
            bgr = cv2.imread(str(image), cv2.IMREAD_COLOR)
            if bgr is None:
                bilan["illisibles"].append(f"{jeu}/{image.name}")
                continue
            rgb = appliquer(cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB), variante)
            _ecrire(dst_images / (image.stem + ".png"), rgb)
            etiquette = src_labels / (image.stem + ".txt")
            if etiquette.exists():
                shutil.copy2(etiquette, dst_labels / etiquette.name)
            else:
                bilan["etiquettes_sans_image"].append(f"{jeu}/{image.stem}")
            n += 1
        bilan["images"][jeu] = n

    modele = yaml.safe_load((data / "data.yaml").read_text(encoding="utf-8"))
    modele["path"] = str(out.resolve())
    modele["train"], modele["val"] = "images/train", "images/val"
    modele.pop("test", None)
    (out / "data.yaml").write_text(yaml.safe_dump(modele, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return bilan


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data", type=Path, required=True, help="dossier du jeu YOLO (images/, labels/, data.yaml)")
    p.add_argument("--variante", choices=list(VARIANTES), required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    bilan = deriver_jeu_yolo(a.data, a.variante, a.out)
    print("Images traitées :", bilan["images"])
    for cle in ("illisibles", "etiquettes_sans_image"):
        if bilan[cle]:
            print(f"  ATTENTION {cle} :", bilan[cle])
    print(f"data.yaml écrit dans {a.out / 'data.yaml'}")


if __name__ == "__main__":
    main()
