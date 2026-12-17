"""Inventaire des fichiers collectés : pages, couche de texte, résolution, orientation."""
from __future__ import annotations

import csv
import hashlib
from collections.abc import Iterator
from dataclasses import asdict, dataclass, fields
from pathlib import Path

import pypdf
from PIL import ExifTags, Image

from .configuration import Configuration
from .pretraitement import EXTENSIONS_IMAGE

CLE_ORIENTATION_EXIF = next(k for k, v in ExifTags.TAGS.items() if v == "Orientation")


@dataclass(frozen=True)
class LignePage:
    empreinte_fichier: str
    nom_fichier: str
    numero_page: int
    type_fichier: str
    largeur_points: float
    hauteur_points: float
    rotation_pdf: int
    caracteres_texte: int
    couche_texte: bool
    nombre_images: int
    resolution_estimee_dpi: float
    orientation_exif: int
    producteur: str
    createur: str


def empreinte_sha256(chemin: Path) -> str:
    resume = hashlib.sha256()
    with chemin.open("rb") as flux:
        for bloc in iter(lambda: flux.read(1 << 20), b""):
            resume.update(bloc)
    return resume.hexdigest()


def _dimensions_images(page: pypdf.PageObject) -> list[tuple[int, int]]:
    """Dimensions des images incorporées, lues sans décoder les pixels."""
    ressources = page.get("/Resources")
    if ressources is None:
        return []
    objets = ressources.get_object().get("/XObject")  # type: ignore[union-attr]
    if objets is None:
        return []
    objets = objets.get_object()
    dimensions = []
    for nom in objets:
        objet = objets[nom].get_object()
        if objet.get("/Subtype") == "/Image":
            dimensions.append((int(objet["/Width"]), int(objet["/Height"])))
    return dimensions


def _inventorier_pdf(chemin: Path, empreinte: str, nom: str, seuil: int) -> Iterator[LignePage]:
    lecteur = pypdf.PdfReader(str(chemin))
    metadonnees = lecteur.metadata
    producteur = str(metadonnees.producer or "") if metadonnees else ""
    createur = str(metadonnees.creator or "") if metadonnees else ""
    for numero, page in enumerate(lecteur.pages, start=1):
        largeur = float(page.mediabox.width)
        hauteur = float(page.mediabox.height)
        caracteres = len((page.extract_text() or "").strip())
        images = _dimensions_images(page)
        resolution = max((w / (largeur / 72.0) for w, _ in images), default=0.0)
        yield LignePage(
            empreinte, nom, numero, "pdf", largeur, hauteur, int(page.get("/Rotate", 0)),
            caracteres, caracteres >= seuil, len(images), round(resolution, 1), 0,
            producteur, createur,
        )


def _inventorier_image(chemin: Path, empreinte: str, nom: str) -> Iterator[LignePage]:
    with Image.open(chemin) as image:
        largeur, hauteur = image.size
        orientation = int(image.getexif().get(CLE_ORIENTATION_EXIF, 1))
        resolution = float(image.info.get("dpi", (0, 0))[0])
    yield LignePage(
        empreinte, nom, 1, "image", float(largeur), float(hauteur), 0, 0, False, 1,
        resolution, orientation, "", "",
    )


def inventorier_fichier(chemin: Path, configuration: Configuration) -> Iterator[LignePage]:
    empreinte = empreinte_sha256(chemin)
    nom = chemin.name if configuration.inclure_noms_fichiers else ""
    suffixe = chemin.suffix.lower()
    if suffixe == ".pdf":
        yield from _inventorier_pdf(
            chemin, empreinte, nom, configuration.seuil_caracteres_couche_texte
        )
    elif suffixe in EXTENSIONS_IMAGE:
        yield from _inventorier_image(chemin, empreinte, nom)


def inventorier_dossier(dossier: Path, configuration: Configuration) -> list[LignePage]:
    lignes: list[LignePage] = []
    for chemin in sorted(dossier.rglob("*")):
        if chemin.is_file():
            lignes.extend(inventorier_fichier(chemin, configuration))
    return lignes


def ecrire_csv(lignes: list[LignePage], sortie: Path) -> None:
    with sortie.open("w", newline="", encoding="utf-8") as flux:
        auteur = csv.DictWriter(flux, fieldnames=[f.name for f in fields(LignePage)])
        auteur.writeheader()
        for ligne in lignes:
            auteur.writerow(asdict(ligne))
