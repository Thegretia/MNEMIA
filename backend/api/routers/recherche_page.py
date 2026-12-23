from typing import Annotated  # pour déclarer les dépendances

from fastapi import (  # outils FastAPI
    APIRouter,
    Depends,
    File,
    HTTPException,
    UploadFile,
)
from sqlalchemy.orm import Session  # la connexion à la base

from backend.api.dependencies import CurrentUser  # la connexion du socle
from backend.api.rate_limits import per_user_rate_limit  # limite de débit par compte
from backend.core.config import get_settings  # réglages (limite d'upload)
from backend.db.session import get_db  # la base
from backend.services.fichier_page import FichierRefuse, controler  # vérification
from backend.services.lecture_page import (  # lecture de la page
    OCRIndisponible,
    lire_page,
)
from backend.services.recherche_page import chercher  # recherche

router = APIRouter(prefix="/recherche", tags=["Recherche par page"])    # groupe dans Swagger


@router.post(
    "/page",
    summary="Rechercher à partir d'une page de garde",
    description=(
        "Accepte un PNG, JPG ou PDF. Le fichier reste temporaire. "
        "Les pages image et les PDF scannés sont lus par Tesseract (français/anglais); "
        "les résultats sont filtrés selon les droits du compte connecté."
    ),
    dependencies=[
        per_user_rate_limit("page_search", "page_search_rate_limit_per_user", "page_search_rate_window_seconds")
    ],
    responses={
        429: {"description": "Trop de recherches par page : réessaie plus tard."},
        415: {"description": "Format de fichier non accepté."},
        422: {"description": "Fichier illisible ou aucun texte OCR détecté."},
        503: {"description": "Tesseract ou ses données de langue sont indisponibles."},
    },
)
def recherche_par_page(
    user: CurrentUser,                              # il faut être connecté
    session: Annotated[Session, Depends(get_db)],   # la base
    fichier: Annotated[UploadFile, File(description="Photo ou PDF de la page")],   # le fichier envoyé
):
    taille_max = get_settings().max_upload_bytes    # limite configurée (50 Mo par défaut)
    contenu = fichier.file.read(taille_max + 1)     # lecture limitée
    try:
        type_fichier = controler(contenu, taille_max)   # je vérifie le fichier
    except FichierRefuse as erreur:
        raise HTTPException(status_code=erreur.code, detail=erreur.message)
    try:
        fiche = lire_page(contenu, type_fichier)    # je lis la page
    except OCRIndisponible as erreur:
        raise HTTPException(503, detail=str(erreur)) from erreur
    if not fiche["texte"]:                          # rien n'a été lu
        raise HTTPException(422, "Page illisible. Envoyez une meilleure image.")
    resultats = chercher(fiche, session, user)      # je cherche selon les droits
    return {
        "fiche_lue": fiche,
        "resultats": resultats,
        "message": None if resultats else "Aucun résultat : essayez une recherche par mots.",
    }                                               # le fichier n'est pas enregistré
