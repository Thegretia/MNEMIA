"""Résumé des vrais mémoires (v1.2.0, D25).

Le corpus synthétique place le résumé dans les premières pages, sous un titre seul sur sa ligne. Les vrais mémoires
s'en écartent : dédicaces et sommaire repoussent la page après la dixième, le titre porte un numéro ou est suivi du
texte, le résumé déborde sur la page suivante, un en-tête et un pied de page l'entourent. À défaut de résumé français,
l'abstract est repris. Rien n'est réécrit : le texte rendu est celui de la page.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence

TITRES = ("resume", "abstract", "summary")
LIGNES_DE_TITRE = 12  # le titre est cherché en haut de page seulement
LONGUEUR_MIN = 150  # en dessous : ligne de sommaire ou page presque vide
LONGUEUR_MAX = 6000
PAGES_ENTETE = 3  # une ligne identique en haut ou en bas d'au moins trois pages est un en-tête ou un pied de page
RE_POINTS_DE_SUITE = re.compile(r"\.{5}|…{2}|(?:\. ){5}")
RE_FIN = re.compile(r"\b\w?ots?[\s-]*cl[ée]f?s?\b|key[\s-]*words?\b", flags=re.IGNORECASE)
RE_TITRE_SUIVI = re.compile(r"^\W*(résumé|resume|abstract|summary)\s*[:\-\u2013]\s*(\w.{30,})$", flags=re.IGNORECASE)
RE_NUMERO_DE_PAGE = re.compile(r"^\W*(?:page\s*)?(?:[ivxlc]{1,7}|\d{1,3})(?:\s*/\s*\d{1,3})?\W*$", flags=re.IGNORECASE)
RE_TITRE_SEUL = re.compile(r"^(?:[ivxlc]{0,5}|\d{0,2})(resume|abstract|summary)$")
AUTRES_TITRES = (
    "abstract", "resume", "summary", "sommaire", "tabledesmatieres", "tableofcontents", "liste", "listof", "glossaire", "sigles",
    "abreviations", "acronymes", "avantpropos", "remerciements", "dedicace", "introduction", "chapitre", "preambule", "fichesignaletique",
)  # fmt: skip


def cle(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in texte if not unicodedata.combining(c) and c.isalnum())


def _cle_repetee(ligne: str) -> str:
    return re.sub(r"\d+", "", cle(ligne))


def entetes(pages: Sequence[Sequence[str]]) -> set[str]:
    """Clés des lignes répétées en haut ou en bas des pages (numéro de page ignoré)."""
    compte: Counter[str] = Counter()
    for lignes in pages:
        compte.update({c for c in (_cle_repetee(x) for x in [*lignes[:3], *lignes[-3:]]) if len(c) >= 4})
    return {c for c, n in compte.items() if n >= PAGES_ENTETE and c not in TITRES}


def titre_en_tete(lignes: Sequence[str]) -> tuple[int, str, str] | None:
    """Rang de la ligne de titre, titre reconnu et texte qui suit sur la même ligne ; None sans titre."""
    for i, ligne in enumerate(lignes[:LIGNES_DE_TITRE]):
        seul = RE_TITRE_SEUL.match(cle(ligne))
        if seul:
            return i, seul.group(1), ""
        suivi = RE_TITRE_SUIVI.match(ligne)
        if suivi:
            return i, cle(suivi.group(1)), suivi.group(2)
    return None


def _utiles(lignes: Sequence[str], repetees: set[str]) -> list[str]:
    return [x.strip() for x in lignes if x.strip() and not RE_NUMERO_DE_PAGE.match(x) and _cle_repetee(x) not in repetees]


def _couper(lignes: list[str], titre: str) -> tuple[list[str], bool]:
    """Lignes avant « Mots-clés », « Keywords » ou l'autre version du résumé ; vrai si une telle fin a été trouvée."""
    gardees: list[str] = []
    for ligne in lignes:
        fin = RE_FIN.search(ligne)
        if fin and fin.start() <= 3:
            return gardees, True
        autre = RE_TITRE_SEUL.match(cle(ligne))
        if autre and autre.group(1) != titre:
            return gardees, True
        gardees.append(ligne)
    return gardees, False


def _commence_par_un_titre(lignes: Sequence[str]) -> bool:
    return any(cle(ligne).startswith(AUTRES_TITRES) and len(ligne) < 60 for ligne in lignes[:3])


def corps_du_resume(pages: Sequence[Sequence[str]], rang: int, repetees: set[str]) -> tuple[str, list[str]] | None:
    """Titre reconnu et lignes du résumé qui commence à la page ``rang`` ; None si la page n'en porte pas."""
    lignes = _utiles(pages[rang], repetees)
    trouve = titre_en_tete(lignes)
    if trouve is None:
        return None
    i, titre, suite = trouve
    corps, fini = _couper([*([suite] if suite else []), *lignes[i + 1 :]], titre)
    if not fini and rang + 1 < len(pages):
        suivante = _utiles(pages[rang + 1], repetees)
        if suivante and not _commence_par_un_titre(suivante):
            reste, fin_trouvee = _couper(suivante, titre)
            # La page suivante appartient au résumé si elle porte ses mots-clés, ou si la phrase n'est pas finie.
            if fin_trouvee or (corps and corps[-1].rstrip()[-1:] not in ".!?»"):
                corps += reste
    texte = " ".join(corps)
    if len(texte) < LONGUEUR_MIN or len(texte) > LONGUEUR_MAX or len(RE_POINTS_DE_SUITE.findall(texte)) > 3:
        return None
    return titre, corps


def chercher_resume(pages: Sequence[Sequence[str]]) -> tuple[int, list[str]] | None:
    """Rang de la page et lignes du résumé ; le français d'abord, sinon l'abstract. None si rien n'est sûr."""
    repetees = entetes(pages)
    candidats = {}
    for rang in range(len(pages)):  # page 0 comprise : un fichier déposé sans couverture peut commencer par son résumé
        trouve = corps_du_resume(pages, rang, repetees)
        if trouve and trouve[0] not in candidats:
            candidats[trouve[0]] = (rang, trouve[1])
    return next((candidats[titre] for titre in TITRES if titre in candidats), None)
