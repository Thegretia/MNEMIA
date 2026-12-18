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

"""

from __future__ import annotations

import argparse
import csv
import hashlib
import pathlib
import time

import numpy as np
import pymupdf
from PIL import Image

TAILLE = 224
MOYENNE = np.array([0.485, 0.456, 0.406], dtype=np.float32)
ECART_TYPE = np.array([0.229, 0.224, 0.225], dtype=np.float32)
MODES = ("letterbox", "stretch")
# Le modèle de branche_image_mobilenetv3 est entraîné avec transforms.Resize((224, 224)),
# un étirement bilinéaire : c'est le mode par défaut pour que l'inférence voie les mêmes
# pixels que l'entraînement. « letterbox » reste disponible pour un réentraînement comparé.
MODE_DEFAUT = "stretch"
EXTENSIONS_IMAGES = {".png", ".jpg", ".jpeg", ".tif", ".tiff"}


def document_id(chemin) -> str:
    """Identifiant du manifeste (format d'Aelle) : DOC- + 16 car. du SHA-256 du fichier."""
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloc)
    return "DOC-" + h.hexdigest()[:16]


def charger_page(chemin, page: int = 1, dpi: int = 150) -> Image.Image:
    """Charge une page : rendu PyMuPDF pour un PDF, ouverture directe pour une image."""
    chemin = pathlib.Path(chemin)
    if chemin.suffix.lower() == ".pdf":
        with pymupdf.open(chemin) as doc:
            if not 1 <= page <= len(doc):
                raise ValueError(f"page {page} absente ({len(doc)} pages)")
            pix = doc[page - 1].get_pixmap(
                matrix=pymupdf.Matrix(dpi / 72, dpi / 72), alpha=False
            )
            return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    if chemin.suffix.lower() in EXTENSIONS_IMAGES:
        with Image.open(chemin) as im:
            im.load()
            return im.copy()
    raise ValueError(f"format non pris en charge : {chemin.suffix}")


def en_rvb(image: Image.Image) -> Image.Image:
    """Convertit en RVB ; une transparence est posée sur fond blanc."""
    if image.mode in ("RGBA", "LA") or (
        image.mode == "P" and "transparency" in image.info
    ):
        rgba = image.convert("RGBA")
        fond = Image.new("RGBA", rgba.size, (255, 255, 255, 255))
        return Image.alpha_composite(fond, rgba).convert("RGB")
    return image.convert("RGB")


def redimensionner(
    image: Image.Image, taille: int = TAILLE, mode: str = MODE_DEFAUT
) -> Image.Image:
    """Redimensionne en carré `taille` x `taille`.

    letterbox : ratio conservé, centré sur fond blanc (pas de déformation).
    stretch   : étirement bilinéaire sur tout le carré, comme torchvision Resize.
    """
    if mode not in MODES:
        raise ValueError(f"mode inconnu : {mode} (attendu : {', '.join(MODES)})")
    if mode == "stretch":
        return image.resize((taille, taille), Image.Resampling.BILINEAR)
    echelle = taille / max(image.size)
    largeur = max(1, round(image.width * echelle))
    hauteur = max(1, round(image.height * echelle))
    reduite = image.resize((largeur, hauteur), Image.Resampling.BICUBIC)
    fond = Image.new("RGB", (taille, taille), (255, 255, 255))
    fond.paste(reduite, ((taille - largeur) // 2, (taille - hauteur) // 2))
    return fond


def normaliser(image: Image.Image) -> np.ndarray:
    """Image RVB -> tableau float32 (3, H, W) normalisé ImageNet."""
    pixels = np.asarray(image, dtype=np.float32) / 255.0
    pixels = (pixels - MOYENNE) / ECART_TYPE
    return np.ascontiguousarray(pixels.transpose(2, 0, 1), dtype=np.float32)


def preparer_image(
    chemin, page: int = 1, dpi: int = 150, taille: int = TAILLE, mode: str = MODE_DEFAUT
) -> np.ndarray:
    """Chaîne complète : fichier -> tableau (3, taille, taille) prêt pour MobileNetV3."""
    image = en_rvb(charger_page(chemin, page=page, dpi=dpi))
    return normaliser(redimensionner(image, taille=taille, mode=mode))


def controler(tableau: np.ndarray, taille: int = TAILLE) -> list[str]:
    """Retourne la liste des alertes (vide si le tableau est conforme)."""
    alertes = []
    if tableau.shape != (3, taille, taille):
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


def traiter_dossier(src, out, manifest=None, mode=MODE_DEFAUT, dpi=150, apercus=True):
    """Traite tous les fichiers d'un dossier et écrit `index_images_224.csv`.

    Un fichier illisible est isolé (alerte ERREUR) sans arrêter le lot.
    Avec `apercus`, l'image 224x224 (avant normalisation) est enregistrée en PNG.
    """
    src, out = pathlib.Path(src), pathlib.Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ids = None
    if manifest:
        with open(manifest, newline="", encoding="utf-8") as f:
            lecteur = csv.DictReader(f)
            col = next(
                (c for c in ("document_id", "doc_id") if c in lecteur.fieldnames),
                None,
            )
            if col is None:
                raise SystemExit("colonne document_id introuvable dans le manifeste")
            ids = {r[col] for r in lecteur}
    fichiers = sorted(
        p for p in src.iterdir() if p.suffix.lower() in EXTENSIONS_IMAGES | {".pdf"}
    )
    lignes = []
    for chemin in fichiers:
        doc_id = document_id(chemin)
        ligne = {"document_id": doc_id, "fichier": chemin.name}
        debut = time.perf_counter()
        try:
            source = en_rvb(charger_page(chemin, dpi=dpi))
            carre = redimensionner(source, mode=mode)
            tableau = normaliser(carre)
            alertes = controler(tableau)
            if ids is not None and doc_id not in ids:
                alertes.append("document_id_absent_du_manifeste")
            if apercus:
                carre.save(out / f"{doc_id}_224.png")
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
        except Exception as erreur:  # noqa: BLE001 - isoler le fichier fautif
            ligne["alertes"] = f"ERREUR: {erreur}"
        lignes.append(ligne)
    champs = [
        "document_id",
        "fichier",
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
    with open(out / "index_images_224.csv", "w", newline="", encoding="utf-8") as f:
        ecrivain = csv.DictWriter(f, fieldnames=champs, restval="")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    nb = sum(1 for ligne in lignes if ligne["alertes"] != "ok")
    print(f"{len(lignes)} fichiers, {nb} alertes")
    return lignes


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", required=True, help="dossier des PDF / images")
    ap.add_argument("--out", required=True, help="dossier de sortie (privé)")
    ap.add_argument("--manifest", help="manifeste CSV (colonne document_id)")
    ap.add_argument("--mode", choices=MODES, default=MODE_DEFAUT)
    ap.add_argument("--dpi", type=int, default=150)
    ap.add_argument("--sans-apercus", action="store_true")
    a = ap.parse_args()
    traiter_dossier(a.src, a.out, a.manifest, a.mode, a.dpi, not a.sans_apercus)
