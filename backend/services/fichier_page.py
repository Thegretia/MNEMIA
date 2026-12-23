from io import BytesIO  # pour lire le fichier directement en mémoire

from PIL import Image  # pour ouvrir les images
from pypdf import PdfReader  # pour ouvrir les PDF

TAILLE_MAX = 50 * 1024 * 1024   # valeur par défaut ; la route utilise settings.max_upload_bytes
# Au-delà de 2 x 30 Mpx, Pillow refuse l'image (bombe de décompression) au lieu de saturer la RAM.
Image.MAX_IMAGE_PIXELS = 30_000_000
# Seuls ces décodeurs Pillow touchent un fichier envoyé : les autres (TIFF, PSD, EPS...) concentrent
# l'historique de failles et ne sont jamais appelés, le format étant choisi par signature.
FORMATS_IMAGE = ("JPEG", "PNG")
_SIGNATURES = (b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")
# Autres images reconnues à leur seule signature (GIF, TIFF, BMP, WebP, HEIC) : « format non accepté ».
_AUTRES_IMAGES = (b"GIF8", b"II*\x00", b"MM\x00*", b"BM", b"RIFF")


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
    if not contenu.startswith(_SIGNATURES):         # ni JPEG ni PNG : refusé avant tout décodage
        if contenu.startswith(_AUTRES_IMAGES) or contenu[4:12] in (b"ftypheic", b"ftypheix"):
            raise FichierRefuse(415, "Format accepté : PDF, JPG ou PNG.")
        raise FichierRefuse(422, "Image illisible. Reprenez la photo.")
    try:
        with Image.open(BytesIO(contenu), formats=FORMATS_IMAGE) as image:
            image.load()                            # je la charge en entier pour voir si elle est abîmée
    except Exception:  # noqa: BLE001 - toute erreur de Pillow signifie « illisible »
        raise FichierRefuse(422, "Image illisible. Reprenez la photo.")
    return "image"                                  # c'est une bonne image