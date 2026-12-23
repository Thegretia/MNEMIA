"""Pipeline image pour MobileNetV3 : rendu, redimensionnement et normalisation.

Une page (PDF, PNG, JPEG ou TIFF) devient un tableau float32 de forme (3, 224, 224),
normalisé avec les statistiques ImageNet, prêt à être donné à MobileNetV3
(poids pré-entraînés torchvision).

Étapes :
1. chargement  : PDF -> page rendue à `dpi` ; image -> ouverte telle quelle ;
2. RVB         : conversion en 3 canaux (gris, RGBA, palette acceptés) ;
3. taille      : `stretch` (étirement bilinéaire, par défaut) ou `letterbox` (ratio
   conservé, marges blanches) ;
4. normalisation : (pixel / 255 - moyenne) / écart-type, par canal ;
5. contrôle    : tableau fini, bonne forme, page non blanche.

Identifiants : ceux de la chaîne (``MNM-XXXXXX``). ``traiter_corpus`` lit la page 1 de chaque
document du développement depuis ``documents.json`` ; ``traiter_dossier`` reconnaît l'identifiant
dans le nom du fichier (``MNM-000012.pdf``, ``MNM-000012_p1.png``) et signale un nom hors contrat.
La taille peut être carrée (224, par défaut) ou portrait (``(320, 224)`` = hauteur, largeur),
le réglage retenu par la branche de NOUMEDEM le 18/12.

Usage (depuis ai-service/axe1) :
    python -m sous_axe_1_2_classification.pipeline_image --corpus --out <dossier privé>
    python -m sous_axe_1_2_classification.pipeline_image --src <dossier> --out <dossier privé>
"""

from __future__ import annotations

import argparse
import csv
import pathlib
import time

import numpy as np
import pymupdf
from PIL import Image

from commun.config import Configuration, charger_configuration
from commun.corpus import charger_corpus, doc_id_depuis_nom

TAILLE = 224
FORME_PORTRAIT = (320, 224)  # hauteur, largeur : page A4 sans déformation forte
MOYENNE = np.array([0.485, 0.456, 0.406], dtype=np.float32)
ECART_TYPE = np.array([0.229, 0.224, 0.225], dtype=np.float32)
MODES = ("letterbox", "stretch")
# Le modèle de branche_image_mobilenetv3 est entraîné avec transforms.Resize((224, 224)),
# un étirement bilinéaire : c'est le mode par défaut pour que l'inférence voie les mêmes
# pixels que l'entraînement. « letterbox » reste disponible pour un réentraînement comparé.
MODE_DEFAUT = "stretch"
EXTENSIONS_IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


Taille = int | tuple[int, int]


def dimensions(taille: Taille) -> tuple[int, int]:
    """``taille`` -> (hauteur, largeur) ; un entier donne un carré."""
    if isinstance(taille, int):
        return taille, taille
    hauteur, largeur = taille
    return int(hauteur), int(largeur)


def doc_id_du_fichier(chemin) -> str | None:
    """Identifiant de la chaîne lu dans le nom du fichier, ou None s'il n'y en a pas."""
    return doc_id_depuis_nom(pathlib.Path(chemin).name)


def charger_page(chemin, page: int = 1, dpi: int = 150) -> Image.Image:
    """Charge une page : rendu PyMuPDF pour un PDF, ouverture directe pour une image."""
    chemin = pathlib.Path(chemin)
    if chemin.suffix.lower() == ".pdf":
        with pymupdf.open(chemin) as doc:
            if not 1 <= page <= len(doc):
                raise ValueError(f"page {page} absente ({len(doc)} pages)")
            pix = doc[page - 1].get_pixmap(matrix=pymupdf.Matrix(dpi / 72, dpi / 72), alpha=False)
            return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if chemin.suffix.lower() in EXTENSIONS_IMAGES:
        with Image.open(chemin) as im:
            im.load()
            return im.copy()
    raise ValueError(f"format non pris en charge : {chemin.suffix}")


def en_rvb(image: Image.Image) -> Image.Image:
    """Convertit en RVB ; une transparence est posée sur fond blanc."""
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        fond = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(fond, rgba).convert("RGB")
    return image.convert("RGB")


def redimensionner(image: Image.Image, taille: Taille = TAILLE, mode: str = MODE_DEFAUT) -> Image.Image:
    """Redimensionne en `taille` (carré) ou (hauteur, largeur).

    letterbox : ratio conservé, centré sur fond blanc (pas de déformation).
    stretch   : étirement bilinéaire sur toute la cible, comme torchvision Resize.
    """
    if mode not in MODES:
        raise ValueError(f"mode inconnu : {mode} (attendu : {', '.join(MODES)})")
    cible_h, cible_l = dimensions(taille)
    if mode == "stretch":
        return image.resize((cible_l, cible_h), Image.Resampling.BILINEAR)
    echelle = min(cible_l / image.width, cible_h / image.height)
    largeur = max(1, round(image.width * echelle))
    hauteur = max(1, round(image.height * echelle))
    reduite = image.resize((largeur, hauteur), Image.Resampling.BICUBIC)
    fond = Image.new("RGB", (cible_l, cible_h), (255, 255, 255))
    fond.paste(reduite, ((cible_l - largeur) // 2, (cible_h - hauteur) // 2))
    return fond


def normaliser(image: Image.Image) -> np.ndarray:
    """Image RVB -> tableau float32 (3, H, W) normalisé ImageNet."""
    pixels = np.asarray(image, dtype=np.float32) / 255.0
    pixels = (pixels - MOYENNE) / ECART_TYPE
    return np.ascontiguousarray(pixels.transpose(2, 0, 1), dtype=np.float32)


def preparer_image(chemin, page: int = 1, dpi: int = 150, taille: Taille = TAILLE, mode: str = MODE_DEFAUT) -> np.ndarray:
    """Chaîne complète : fichier -> tableau (3, hauteur, largeur) prêt pour MobileNetV3."""
    image = en_rvb(charger_page(chemin, page=page, dpi=dpi))
    return normaliser(redimensionner(image, taille=taille, mode=mode))


def controler(tableau: np.ndarray, taille: Taille = TAILLE) -> list[str]:
    """Retourne la liste des alertes (vide si le tableau est conforme)."""
    alertes = []
    if tableau.shape != (3, *dimensions(taille)):
        alertes.append(f"forme_{tableau.shape}")
    if tableau.dtype != np.float32:
        alertes.append(f"type_{tableau.dtype}")
    if not np.isfinite(tableau).all():
        alertes.append("valeurs_non_finies")
    elif float(tableau.std(axis=(1, 2)).max()) < 0.05:  # écart-type par canal
        alertes.append("page_quasi_uniforme")
    return alertes


def to_tensor(tableau: np.ndarray):
    """Convertit en tenseur torch (nécessite torch, importé à la demande)."""
    import torch

    return torch.from_numpy(tableau)


CHAMPS_INDEX = [
    "doc_id",
    "fichier",
    "split",
    "largeur_source",
    "hauteur_source",
    "forme",
    "moyenne",
    "ecart_type",
    "min",
    "max",
    "duree_ms",
    "alertes",
]


def _traiter(
    chemin, doc_id: str | None, out: pathlib.Path, mode: str, dpi: int, taille: Taille, apercus: bool, alertes_amont: list[str]
) -> dict:
    ligne: dict = {"doc_id": doc_id or "", "fichier": pathlib.Path(chemin).name}
    debut = time.perf_counter()
    try:
        source = en_rvb(charger_page(chemin, dpi=dpi))
        cible = redimensionner(source, taille=taille, mode=mode)
        tableau = normaliser(cible)
        alertes = alertes_amont + controler(tableau, taille)
        if apercus and doc_id:
            hauteur, largeur = dimensions(taille)
            cible.save(out / f"{doc_id}_{hauteur}x{largeur}.png")
        ligne.update(
            largeur_source=source.width,
            hauteur_source=source.height,
            forme=f"3x{tableau.shape[1]}x{tableau.shape[2]}",
            moyenne=round(float(tableau.mean()), 3),
            ecart_type=round(float(tableau.std()), 3),
            min=round(float(tableau.min()), 3),
            max=round(float(tableau.max()), 3),
            duree_ms=round((time.perf_counter() - debut) * 1000),
            alertes=";".join(alertes) or "ok",
        )
    except Exception as erreur:
        ligne["alertes"] = f"ERREUR: {erreur}"
    return ligne


def _ecrire_index(lignes: list[dict], out: pathlib.Path, taille: Taille) -> pathlib.Path:
    hauteur, largeur = dimensions(taille)
    nom = "index_images_224.csv" if (hauteur, largeur) == (TAILLE, TAILLE) else f"index_images_{hauteur}x{largeur}.csv"
    with open(out / nom, "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=CHAMPS_INDEX, restval="")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    nb = sum(1 for ligne in lignes if ligne["alertes"] != "ok")
    print(f"{len(lignes)} fichiers, {nb} alertes -> {out / nom}")
    return out / nom


def traiter_corpus(out, config: Configuration | None = None, mode=MODE_DEFAUT, taille: Taille = TAILLE, apercus=False):
    """Prépare la page 1 de chaque document du développement (identifiants de la chaîne)."""
    out = pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    lignes = []
    for document in charger_corpus(config or charger_configuration()):
        ligne = _traiter(document.page1, document.doc_id, out, mode, 150, taille, apercus, [])
        ligne["split"] = document.split
        lignes.append(ligne)
    _ecrire_index(lignes, out, taille)
    return lignes


def traiter_dossier(src, out, manifest=None, mode=MODE_DEFAUT, dpi=150, apercus=True, taille: Taille = TAILLE):
    """Traite tous les fichiers d'un dossier et écrit l'index des images préparées.

    L'identifiant est lu dans le nom du fichier (MNM-XXXXXX). Un fichier sans identifiant de la
    chaîne est signalé (``doc_id_hors_contrat``) ; un fichier illisible est isolé (alerte ERREUR)
    sans arrêter le lot. Le manifeste facultatif est un ``documents.json`` ou un CSV à colonne ``doc_id``.
    """
    src, out = pathlib.Path(src), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ids = lire_ids_manifeste(manifest) if manifest else None
    fichiers = sorted(p for p in src.iterdir() if p.suffix.lower() in EXTENSIONS_IMAGES | {".pdf"})
    lignes = []
    for chemin in fichiers:
        doc_id = doc_id_du_fichier(chemin)
        alertes = []
        if doc_id is None:
            alertes.append("doc_id_hors_contrat")
        elif ids is not None and doc_id not in ids:
            alertes.append("doc_id_absent_du_manifeste")
        lignes.append(_traiter(chemin, doc_id, out, mode, dpi, taille, apercus, alertes))
    _ecrire_index(lignes, out, taille)
    return lignes


def lire_ids_manifeste(manifest) -> set[str]:
    chemin = pathlib.Path(manifest)
    if chemin.suffix.lower() == ".json":
        import json

        return {d["doc_id"] for d in json.loads(chemin.read_text(encoding="utf-8"))["documents"]}
    with open(chemin, newline="", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        if "doc_id" not in (lecteur.fieldnames or []):
            raise SystemExit("colonne doc_id introuvable dans le manifeste")
        return {r["doc_id"] for r in lecteur}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = ap.add_mutually_exclusive_group(required=True)
    source.add_argument("--corpus", action="store_true", help="page 1 des documents du développement")
    source.add_argument("--src", help="dossier des PDF / images nommés MNM-XXXXXX")
    ap.add_argument("--out", required=True, help="dossier de sortie (privé)")
    ap.add_argument("--manifest", help="documents.json ou CSV à colonne doc_id (avec --src)")
    ap.add_argument("--mode", choices=MODES, default=MODE_DEFAUT)
    ap.add_argument("--portrait", action="store_true", help="320 x 224 (hauteur x largeur) au lieu de 224 x 224")
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--apercus", action="store_true")
    a = ap.parse_args()
    forme: Taille = FORME_PORTRAIT if a.portrait else TAILLE
    if a.corpus:
        traiter_corpus(a.out, mode=a.mode, taille=forme, apercus=a.apercus)
    else:
        traiter_dossier(a.src, a.out, a.manifest, a.mode, a.dpi, a.apercus, forme)
