import re                       # pour découper en mots
import unicodedata              # pour enlever les accents
from datetime import date       # pour la date du jour

from sqlalchemy import select           # pour interroger la base
from sqlalchemy.orm import Session      # la connexion à la base

from backend.db.models.catalog import Memory        # la table des mémoires
from backend.domain.enums import AccessLevel, PublicationStatus, ReviewStatus   # les statuts

SEUIL = 0.5     # la moitié des mots du thème au minimum


def mots(texte: str) -> set[str]:       # les mots utiles d'un texte
    decompose = unicodedata.normalize("NFKD", texte.lower())    # minuscules, accents séparés
    propre = "".join(c for c in decompose if not unicodedata.combining(c))  # sans accents
    return {m for m in re.findall(r"[a-z0-9]+", propre) if len(m) > 3}      # sans les petits mots


def visible(memoire: Memory) -> bool:   # a-t-on le droit de le montrer ?
    if memoire.access_level == AccessLevel.NORMAL:      # accès normal
        return True
    if memoire.access_level == AccessLevel.EMBARGOED:   # sous embargo
        return memoire.embargo_until < date.today()     # visible après la date
    return False                                        # confidentiel : toujours caché


def chercher(fiche: dict, session: Session) -> list[dict]:     # recherche dans la base
    mots_page = mots(fiche["texte"])                    # les mots lus sur la page
    requete = select(Memory).where(                     # seulement les mémoires
        Memory.publication_status == PublicationStatus.PUBLISHED,   # publiés
        Memory.review_status == ReviewStatus.APPROVED,              # et approuvés
    )
    resultats = []
    for memoire in session.scalars(requete):            # je les parcours
        mots_theme = mots(memoire.theme)                # les mots du thème
        if not visible(memoire) or not mots_theme:      # interdit ou thème vide
            continue
        score = len(mots_theme & mots_page) / len(mots_theme)   # part des mots retrouvés
        if score >= SEUIL:
            resultats.append({"id": str(memoire.id), "theme": memoire.theme,
                              "annee": memoire.year, "score": round(score, 2)})
    return sorted(resultats, key=lambda r: r["score"], reverse=True)[:5]    # les 5 meilleurs