import os                                       # pour lire les variables d'environnement

from fastapi import HTTPException, Security     # erreurs et sécurité FastAPI
from fastapi.security import APIKeyHeader       # lire une valeur dans l'en-tête

ROLES_RECHERCHE = {"etudiant", "enseignant", "personnel", "administrateur"}   # qui peut chercher

entete_role = APIKeyHeader(name="X-Role-Test", auto_error=False)    # rôle de test


def role_connecte(role: str | None = Security(entete_role)) -> str:    # à remplacer par la vraie session
    if os.getenv("AUTH_TEST") != "1" or not role:       # test désactivé ou pas de rôle
        raise HTTPException(401, "Connexion requise.")  # pas connecté
    if role not in ROLES_RECHERCHE:                     # rôle non prévu
        raise HTTPException(403, "Accès refusé.")       # interdit
    return role                                         # je renvoie le rôle