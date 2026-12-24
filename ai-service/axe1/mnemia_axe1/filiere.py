"""Filière du mémoire, choisie dans la liste tenue par le backend (table ``programs``).

Le pipeline n'invente jamais de filière : il cherche dans le texte de la page de garde le nom ou le code de celles qu'on
lui donne. Une ligne « Option : » ou « Filière : » passe avant une simple mention, et une mention avant le nom du
département. Deux filières à égalité, ou aucune, laissent le champ vide."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Mapping

ANNONCE = re.compile(r"\b(filieres?|options?|specialites?|parcours|mentions?|programmes?)\b")
DEPARTEMENT = re.compile(r"\bdepartements?\b")
LONGUEUR_NOM_MIN = 6
# Un code court se trouve par hasard dans un titre (« IA » désigne aussi l'intelligence artificielle) : il n'est retenu
# que seul après le mot qui l'annonce (« Option : IA »).
LONGUEUR_CODE_SUR = 4


def _simple(texte: str) -> str:
    """Minuscules sans accent ni marque du pluriel : « Génie Réseau et Télécommunication » désigne « Réseaux et Télécommunications »."""
    decompose = unicodedata.normalize("NFKD", texte.casefold())
    mots = re.findall(r"[a-z0-9]+", "".join(c for c in decompose if not unicodedata.combining(c)))
    return " ".join(m[:-1] if len(m) > LONGUEUR_CODE_SUR and m[-1] in "sx" else m for m in mots)


def _contient(texte: str, mots: str) -> bool:
    return bool(mots) and f" {mots} " in f" {texte} "


def _rang(ligne: str, precedente: str) -> int:
    if ANNONCE.search(ligne) or ANNONCE.search(precedente):
        return 3
    return 1 if DEPARTEMENT.search(ligne) or DEPARTEMENT.search(precedente) else 2


def _reste(ligne: str) -> str:
    return " ".join(ANNONCE.sub(" ", ligne).split())


def trouver_filiere(texte: str, filieres: Iterable[Mapping[str, str]]) -> dict[str, str] | None:
    lignes = [ligne.strip() for ligne in texte.splitlines() if _simple(ligne)]
    simples = [_simple(ligne) for ligne in lignes]
    # (code, nom simplifié, rang, texte lu)
    trouvees: list[tuple[str, str, int, str]] = []
    for filiere in filieres:
        code, nom = _simple(filiere["code"]), _simple(filiere["name"])
        for i, simple in enumerate(simples):
            rang = _rang(simple, simples[i - 1] if i else "")
            suite = simples[i + 1] if i + 1 < len(simples) else ""
            if len(nom) >= LONGUEUR_NOM_MIN and _contient(simple, nom):
                trouvees.append((filiere["code"], nom, rang, lignes[i]))
            elif len(nom) >= LONGUEUR_NOM_MIN and suite and not _contient(suite, nom) and _contient(f"{simple} {suite}", nom):
                trouvees.append((filiere["code"], nom, rang, f"{lignes[i]}\n{lignes[i + 1]}"))  # nom coupé en deux lignes
            elif (len(code) >= LONGUEUR_CODE_SUR and _contient(simple, code)) or (rang == 3 and _reste(simple) == code):
                trouvees.append((filiere["code"], nom, rang, lignes[i]))
    if not trouvees:
        return None
    meilleur = max(rang for _, _, rang, _ in trouvees)
    retenues = [t for t in trouvees if t[2] == meilleur]
    # « Génie informatique » contient « Informatique » : le nom le plus précis l'emporte.
    retenues = [t for t in retenues if not any(t[1] != autre[1] and _contient(autre[1], t[1]) for autre in retenues)]
    if len({t[0] for t in retenues}) != 1:
        return None
    return {"code": retenues[0][0], "source_text": retenues[0][3]}
