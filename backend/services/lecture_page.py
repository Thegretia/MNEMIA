import logging                  # pour signaler une image ignorée
import os                       # pour vérifier si un fichier existe
import re                       # pour chercher l'année
from io import BytesIO          # pour lire le fichier en mémoire

import pytesseract                      # pour lire le texte d'une image
from PIL import Image, ImageOps         # pour préparer l'image
from pypdf import PdfReader             # pour lire les PDF
from pytesseract.pytesseract import TesseractError, TesseractNotFoundError

logger = logging.getLogger(__name__)

CHEMIN_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"  # où Windows l'installe
if os.path.exists(CHEMIN_TESSERACT):
    pytesseract.pytesseract.tesseract_cmd = CHEMIN_TESSERACT    # je donne le chemin


class OCRIndisponible(RuntimeError):
    """Tesseract ou ses données de langue ne sont pas utilisables."""


IMAGES_PDF_MAX = 3          # une page de garde scannée tient en une image : on borne le temps d'OCR
COTE_MAX_OCR = 3000         # px : au-delà, l'OCR est plus lent sans être plus juste


def lire_image(image: Image.Image) -> str:      # je lis le texte d'une image
    image = ImageOps.exif_transpose(image).convert("L")     # je la remets droite et en gris
    image.thumbnail((COTE_MAX_OCR, COTE_MAX_OCR))           # je la réduis si elle est énorme
    try:
        return pytesseract.image_to_string(image, lang="fra+eng", timeout=25)  # français + anglais
    except (OSError, TesseractError, TesseractNotFoundError, RuntimeError) as erreur:
        raise OCRIndisponible(
            "Tesseract ou ses données de langue fra/eng sont indisponibles."
        ) from erreur


def lire_page(contenu: bytes, type_fichier: str) -> dict:   # lecture temporaire, avant l'axe 1
    if type_fichier == "pdf":
        page = PdfReader(BytesIO(contenu)).pages[0]         # première page
        texte = page.extract_text() or ""                   # son texte
        if not texte.strip():                               # PDF scanné
            textes = []
            for i in list(page.images)[:IMAGES_PDF_MAX]:    # quelques images au plus
                try:
                    image = i.image
                except (OSError, ValueError, NotImplementedError):   # image embarquée illisible
                    logger.warning("Image embarquée illisible ignorée pendant l'OCR.")
                    continue
                if image is not None:
                    textes.append(lire_image(image))
            texte = "\n".join(textes)                       # je lis ses images
    else:
        with Image.open(BytesIO(contenu)) as image:         # je ferme l'image après lecture
            texte = lire_image(image)                       # je lis l'image
    annee = re.search(r"\b20\d{2}\b", texte)                # une année 20xx
    return {"texte": texte.strip(), "annee": int(annee.group()) if annee else None}
