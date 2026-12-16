from fastapi import APIRouter, File, HTTPException, UploadFile    # ce qu'il me faut de FastAPI

from backend.services.fichier_page import TAILLE_MAX, FichierRefuse, controler  # ma vérification
from backend.services.lecture_page import lire_page         # la lecture de la page
from backend.services.recherche_page import chercher        # ma recherche

router = APIRouter(prefix="/recherche", tags=["Recherche par page"])    # pour regrouper dans Swagger


@router.post("/page")                               # on envoie le fichier en POST
def recherche_par_page(fichier: UploadFile = File(...)):    # le fichier est obligatoire
    contenu = fichier.file.read(TAILLE_MAX + 1)     # je ne lis pas plus que la limite + 1
    try:
        type_fichier = controler(contenu)           # je vérifie le fichier
    except FichierRefuse as erreur:                 # s'il est refusé
        raise HTTPException(status_code=erreur.code, detail=erreur.message)  # je renvoie l'erreur
    fiche = lire_page(contenu, type_fichier)        # je lis la page de garde
    resultats = chercher(fiche)                     # je cherche dans les mémoires
    return {                                        # la réponse
        "fiche_lue": fiche,
        "resultats": resultats,
        "message": None if resultats else "Aucun résultat : essayez une recherche par mots.",
    }                                               # le fichier n'est pas ajouté au catalogue