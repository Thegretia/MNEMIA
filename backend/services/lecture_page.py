import os                       # pour vérifier si un fichier existe
import re                       # pour chercher l'année
from io import BytesIO          # pour lire le fichier en mémoire

import pytesseract                      # pour lire le texte d'une image
from PIL import Image, ImageOps         # pour préparer l'image
from pypdf import PdfReader             # pour lire les PDF

CHEMIN_TESSERACT = r"C:\Program Files\Tesseract-OCR\tesseract.exe"  # où Windows l'installe
if os.path.exists(CHEMIN_TESSERACT):
    pytesseract.pytesseract.tesseract_cmd = CHEMIN_TESSERACT    # je donne le chemin


def lire_image(image: Image.Image) -> str:      # je lis le texte d'une image
    image = ImageOps.exif_transpose(image).convert("L")     # je la remets droite et en gris
    return pytesseract.image_to_string(image, lang="fra+eng")   # français + anglais


def lire_page(contenu: bytes, type_fichier: str) -> dict:   # lecture temporaire, avant l'axe 1
    if type_fichier == "pdf":
        page = PdfReader(BytesIO(contenu)).pages[0]         # première page
        texte = page.extract_text() or ""                   # son texte
        if not texte.strip():                               # PDF scanné
            texte = "\n".join(lire_image(i.image) for i in page.images)     # je lis ses images
    else:
        texte = lire_image(Image.open(BytesIO(contenu)))    # je lis l'image
    annee = re.search(r"\b20\d{2}\b", texte)                # une année 20xx
    return {"texte": texte.strip(), "annee": int(annee.group()) if annee else None}