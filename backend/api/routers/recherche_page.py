from typing import Annotated        # pour déclarer les dépendances

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile   # outils FastAPI
from sqlalchemy.orm import Session                  # la connexion à la base

from backend.api.dependencies import CurrentUser    # la connexion du socle
from backend.db.session import get_db               # la base
from backend.services.fichier_page import TAILLE_MAX, FichierRefuse, controler  # vérification
from backend.services.lecture_page import lire_page         # lecture de la page
from backend.services.recherche_page import chercher        # recherche

router = APIRouter(prefix="/recherche", tags=["Recherche par page"])    # groupe dans Swagger


@router.post("/page", summary="Rechercher à partir d'une page de garde")
def recherche_par_page(
    user: CurrentUser,                              # il faut être connecté
    session: Annotated[Session, Depends(get_db)],   # la base
    fichier: UploadFile = File(...),                # le fichier envoyé
):
    contenu = fichier.file.read(TAILLE_MAX + 1)     # lecture limitée
    try:
        type_fichier = controler(contenu)           # je vérifie le fichier
    except FichierRefuse as erreur:
        raise HTTPException(status_code=erreur.code, detail=erreur.message)
    fiche = lire_page(contenu, type_fichier)        # je lis la page
    if not fiche["texte"]:                          # rien n'a été lu
        raise HTTPException(422, "Page illisible. Envoyez une meilleure image.")
    resultats = chercher(fiche, session, user)      # je cherche selon les droits
    return {
        "fiche_lue": fiche,
        "resultats": resultats,
        "message": None if resultats else "Aucun résultat : essayez une recherche par mots.",
    }                                               # le fichier n'est pas enregistré