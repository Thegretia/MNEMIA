"""Images de couverture en entrée de la chaîne : une photo ou un scan JPG/PNG devient un PDF d'une page.

Les vrais dépôts contiennent des couvertures seules, photographiées. L'orientation EXIF est appliquée, la transparence
est posée sur du blanc et la page est mise à la largeur A4, pour que les résolutions de rendu de la chaîne restent
valables. Les pages tournées sans EXIF sont redressées plus loin (règle 10).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageOps

EXTENSIONS_IMAGES = {".jpg", ".jpeg", ".png"}
EXTENSIONS_ENTREE = {".pdf", *EXTENSIONS_IMAGES}
LARGEUR_A4_POUCES, HAUTEUR_A4_POUCES = 210 / 25.4, 297 / 25.4


def est_image(chemin: Path) -> bool:
    return chemin.suffix.lower() in EXTENSIONS_IMAGES


def lister_entrees(entree: Path) -> list[Path]:
    """PDF et images d'un dossier (ou le fichier donné), triés par nom."""
    if entree.is_dir():
        return sorted(p for p in entree.iterdir() if p.is_file() and p.suffix.lower() in EXTENSIONS_ENTREE)
    return [entree]


def ouvrir_image(source: Path) -> Image.Image:
    """Image en RVB, orientée selon son EXIF, transparence posée sur du blanc."""
    with Image.open(source) as ouverte:
        image = ImageOps.exif_transpose(ouverte)
        if image.mode in ("RGBA", "LA", "PA", "P"):
            image = image.convert("RGBA")
            fond = Image.new("RGB", image.size, "white")
            fond.paste(image, mask=image.getchannel("A"))
            image = fond
        return image.convert("RGB")


def image_en_pdf(source: Path | Image.Image, cible: Path) -> Path:
    image = source if isinstance(source, Image.Image) else ouvrir_image(source)
    # Le grand côté de l'image suit celui de l'A4 : une page paysage garde des proportions lisibles.
    pouces = LARGEUR_A4_POUCES if image.width <= image.height else HAUTEUR_A4_POUCES
    image.save(cible, "PDF", resolution=image.width / pouces, quality=95)
    return cible
