from io import BytesIO  # pour lire le fichier directement en mémoire

from PIL import Image  # pour ouvrir les images
from pypdf import PdfReader  # pour ouvrir les PDF

TAILLE_MAX = 50 * 1024 * 1024   # valeur par défaut ; la route utilise settings.max_upload_bytes
# Au-delà de 2 x 30 Mpx, Pillow refuse l'image (bombe de décompression) au lieu de saturer la RAM.
Image.MAX_IMAGE_PIXELS = 30_000_000


class FichierRefuse(Exception):                     # mon erreur pour les fichiers refusés
    def __init__(self, code: int, message: str):    # je donne un code et un message
        super().__init__(message)                   # j'appelle la classe Exception
        self.code = code                            # je garde le code
        self.message = message                      # je garde le message


def controler(contenu: bytes, taille_max: int = TAILLE_MAX) -> str:   # je vérifie le fichier
    if not contenu:                                 # si le fichier est vide
        raise FichierRefuse(422, "Fichier vide.")   # je refuse
    if len(contenu) > taille_max:                   # s'il dépasse la limite configurée
        raise FichierRefuse(413, f"Fichier trop volumineux ({taille_max // (1024 * 1024)} Mo maximum).")
    if contenu.startswith(b"%PDF-"):                # un PDF commence toujours comme ça
        try:                                        # j'essaie de le lire
            if not PdfReader(BytesIO(contenu)).pages:   # s'il n'a aucune page
                raise ValueError("aucune page")         # je le considère illisible
        except Exception:  # noqa: BLE001 - toute erreur de pypdf signifie « illisible »
            raise FichierRefuse(422, "PDF illisible ou protégé.")
        return "pdf"                                # c'est un bon PDF
    try:                                            # sinon je teste si c'est une image
        with Image.open(BytesIO(contenu)) as image:     # j'ouvre l'image
            format_image = image.format             # je regarde son vrai format
            image.load()                            # je la charge en entier pour voir si elle est abîmée
    except Exception:  # noqa: BLE001 - toute erreur de Pillow signifie « illisible »
        raise FichierRefuse(422, "Image illisible. Reprenez la photo.")
    if format_image not in ("JPEG", "PNG"):         # je n'accepte que JPG et PNG
        raise FichierRefuse(415, "Format accepté : PDF, JPG ou PNG.")
    return "image"                                  # c'est une bonne image