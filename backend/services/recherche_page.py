import re                       # pour découper en mots
import unicodedata              # pour enlever les accents
from datetime import date       # pour la date du jour

from sqlalchemy import select           # pour interroger la base
from sqlalchemy.orm import Session, load_only  # la connexion à la base, et le choix des colonnes lues

from backend.db.models.catalog import Memory        # la table des mémoires
from backend.db.models.identity import User
from backend.domain.enums import PublicationStatus, ReviewStatus   # les statuts
from backend.services.memory_access import check_access
from backend.services.search.visibility import local_today

SEUIL = 0.5     # la moitié des mots du thème au minimum


def mots(texte: str) -> set[str]:       # les mots utiles d'un texte
    decompose = unicodedata.normalize("NFKD", texte.lower())    # minuscules, accents séparés
    propre = "".join(c for c in decompose if not unicodedata.combining(c))  # sans accents
    return {m for m in re.findall(r"[a-z0-9]+", propre) if len(m) > 3}      # sans les petits mots


def chercher(
    fiche: dict, session: Session, user: User, today: date | None = None
) -> list[dict]:     # recherche dans la base
    mots_page = mots(fiche["texte"])                    # les mots lus sur la page
    today = today or local_today()
    requete = select(Memory).where(                     # seulement les mémoires
        Memory.publication_status == PublicationStatus.PUBLISHED,   # publiés
        Memory.review_status == ReviewStatus.APPROVED,              # et approuvés
    )
    resultats = []
    # Seules les colonnes utiles sont lues, par paquets : le résumé et les autres champs ne servent pas ici.
    requete = requete.options(load_only(
        Memory.id, Memory.theme, Memory.year, Memory.publication_status, Memory.access_level, Memory.embargo_until,
    )).execution_options(yield_per=500)
    for memoire in session.scalars(requete):            # je les parcours
        mots_theme = mots(memoire.theme or "")          # les mots du thème
        if not check_access(user, memoire, today).allowed or not mots_theme:
            continue
        score = len(mots_theme & mots_page) / len(mots_theme)   # part des mots retrouvés
        if score >= SEUIL:
            resultats.append({"id": str(memoire.id), "theme": memoire.theme,
                              "annee": memoire.year, "score": round(score, 2)})
    return sorted(resultats, key=lambda r: r["score"], reverse=True)[:5]    # les 5 meilleurs
