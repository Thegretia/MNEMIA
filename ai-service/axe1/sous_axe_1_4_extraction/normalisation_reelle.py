"""Normalisation des champs lus sur de vraies couvertures (version v1.1.0).

``normalisation.py`` sert aux versions figées v0.5.0 et v1.0.0 et ne change pas. Ici s'ajoutent les cas observés sur les
vraies pages : libellé resté devant le thème, fonctions (« Maître de conférences », « Chargé de cours »), matricules,
titres composés (« Pr. Dr. », « Dr-Ing. »), deux noms joints par « et ». Rien n'est inventé ni corrigé : une ligne est
gardée ou écartée, et le texte brut reste dans ``extraction.json``.
"""

from __future__ import annotations

import re
import unicodedata

from sous_axe_1_4_extraction.normalisation import espaces, normaliser_annee, normaliser_resume

__all__ = ["normaliser_annee", "normaliser_personnes", "normaliser_resume", "normaliser_theme"]

LIBELLE_THEME = re.compile(
    r"^(th[èeéê]me|sujet|intitul[ée]|titre)(\s+(du|de)\s+(m[ée]moire|rapport|stage|projet|travail))?\s*[:;]\s*", re.IGNORECASE
)
LIBELLE_PERSONNE = re.compile(
    r"^(pr[ée]sent[ée]e?s?|r[ée]dig[ée]e?s?|r[ée]alis[ée]e?s?|[ée]labor[ée]e?s?|soutenue?s?)(\s+et\s+\w+)?(\s+publiquement)?\s+par\b\s*[:;.-]?\s*"
    r"|^par\b\s*[:;.-]?\s*|^auteure?s?\s*[:;]\s*|^noms?\s*((et|&|/)\s*pr[ée]noms?)?\s*[:;]\s*|^[ée]tudiante?s?\s*[:;]\s*"
    r"|^sous\s+(la\s+|l.)?(direction|supervision|encadrement)(\s+acad[ée]mique|\s+professionnelle)?(\s+de)?\s*[:;.-]?\s*"
    r"|^(co-?)?(encadr(ante?|eur|euse|ement|[ée]e?)s?|directeurs?|directrices?|superviseure?s?|ma[iî]tre\s+de\s+stage)(\s+par)?"
    r"(\s+(acad[ée]miques?|professionnel(le)?s?|scientifiques?|universitaires?|industriels?|(de|du)\s+(stage|m[ée]moire|recherche|rapport)))?"
    r"\s*([:;]\s*|$)",
    re.IGNORECASE,
)
TITRE = re.compile(
    r"^((professeure?|docteure?|docteur-ing[ée]nieur|ing[ée]nieure?|monsieur|madame|mademoiselle)\b|(pr|dr|prof|ing|mme|mlle|mr|me|m)(\.|\s|-(?=\w)))"
    r"[\s.\-]*",
    re.IGNORECASE,
)
FONCTION = re.compile(
    r"^(ma[iî]tre\s+(de\s+conf|assistant)|charg[ée]e?\s+d|enseignante?|professeure?\s+(titulaire|des|d.|de\s|associ)|"
    r"assistante?\b|responsable|chef\s|cheffe\s|directeure?\s|directrice\s|directeur$|doctorante?\b|docteure?\s+(en|[èe]s)\b|"
    r"ing[ée]nieure?\s+(en|de|d.|logiciel|informatic|r[ée]seau|syst|principal)|ing[ée]nieure?$|d[ée]veloppeu|consultante?|manager|administrateur|"
    r"g[ée]rante?|coordonnat|[ée]tudiante?\s|niveau|option|fili[èe]re|matricule|universit|enspd|ensp\b|iut\b|d[ée]partement|"
    r"acad[ée]miques?$|professionnel(le)?s?$|grade|jury|pr[ée]sident|rapporteur|examinateur|membre)",
    re.IGNORECASE,
)
MATRICULE = re.compile(r"\(?\s*(matricule\s*[:;.]?\s*)?\b\d{2}[A-Z0-9]*\d{2,}[A-Z0-9]*\b\s*\)?", re.IGNORECASE)
SEPARATEURS = re.compile(r"\s*(?:;|/|\s&\s|\s+et\s+)\s*")
BORDS = " .,;:-\u2013\u2014_|•*'\"«»()[]"


def normaliser_theme(brut: str) -> str:
    """Lignes jointes ; libellé « Thème : » et guillemets englobants retirés."""
    texte = LIBELLE_THEME.sub("", espaces(brut)).strip()
    # Libellé rogné par le recadrage (« HEME : », « JET : ») : fin d'un mot de libellé, suivie de deux-points.
    avant, deux_points, apres = texte.partition(":")
    if deux_points and (
        not avant.strip() or any(mot.endswith(_cle(avant)) for mot in ("theme", "sujet", "titre", "intitule") if _cle(avant))
    ):
        texte = apres.strip()
    if len(texte) > 2 and texte[0] in '«"“' and texte[-1] in '»"”':
        texte = texte[1:-1]
    return texte.strip(" :;")


def _sans_titre(nom: str) -> tuple[str, bool]:
    depart = nom
    while (court := TITRE.sub("", nom, count=1)) != nom:
        nom = court
    return nom, nom != depart


def _cle(nom: str) -> str:
    simple = unicodedata.normalize("NFKD", nom.lower())
    return " ".join(sorted(re.findall(r"[a-z]+", "".join(c for c in simple if not unicodedata.combining(c)))))


def normaliser_personnes(brut: str) -> list[str]:
    """Une valeur par personne, sans titre, grade, fonction ni matricule ; ordre conservé, répétition retirée.

    Un mot isolé n'est gardé que s'il porte un titre (« Pr. KOLO ») ou s'il est en capitales."""
    personnes: list[str] = []
    vues: set[str] = set()
    for ligne in brut.splitlines():
        ligne = LIBELLE_PERSONNE.sub("", espaces(ligne), count=1)
        ligne = MATRICULE.sub(" ", ligne)
        for morceau in SEPARATEURS.split(ligne):
            morceau = espaces(morceau).strip(BORDS.replace(")", "").replace("(", ""))
            if FONCTION.search(morceau):
                continue
            nom, titre = _sans_titre(morceau)
            nom = re.sub(r"\([^)]*\)", " ", nom.split(",")[0])
            nom = espaces(nom).strip(BORDS)
            lettres = [m for m in nom.split() if len(re.findall(r"[^\W\d_]", m)) >= 2]
            if FONCTION.search(nom) or not lettres or len(nom) < 3 or any(c.isdigit() for c in nom):
                continue
            if len(lettres) == 1 and not titre and not nom.isupper():
                continue
            if (cle := _cle(nom)) not in vues:
                vues.add(cle)
                personnes.append(nom)
    return personnes
