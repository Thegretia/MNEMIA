"""Lecture des champs de couverture, version v1.2.0 (candidate).

Écrite d'après les erreurs de v1.1.0 sur 31 vrais documents de la partie développement (décision D23). Les modules de
v1.0.0 et de v1.1.0 (``normalisation.py``, ``normalisation_reelle.py``) restent figés. Ce qui change :

- les personnes sont lues colonne par colonne : un titre (« Dr », « M. ») ouvre une personne, la ligne suivante la
  complète si c'est la fin d'un nom coupé (« Dr EXEMPLE ALPHA » puis « BETA »), sinon c'est une fonction ;
- « Sous l'encadrement professionnel de » et « Encadreur Professionel » sont reconnus comme des libellés ;
- le thème perd les signes parasites de l'OCR et s'arrête à « Effectué du … », même mal lu.
"""

from __future__ import annotations

import re
import unicodedata

from sous_axe_1_4_extraction.normalisation import espaces
from sous_axe_1_4_extraction.normalisation_reelle import (
    BORDS,
    FONCTION,
    LIBELLE_PERSONNE,
    MATRICULE,
    SEPARATEURS,
    TITRE,
    normaliser_theme,
)

# Reste d'un libellé d'encadrement, entier ou rogné (« ADREUR PROFESSIONEL »).
RESTE_LIBELLE = re.compile(r"enc ?adre|adreur|adrant|supervision|professionn?el|acad[ée]m", re.IGNORECASE)
FONCTION_AJOUT = re.compile(
    r"^(expert|sp[ée]cialiste|attach[ée]|architecte|technicien|analyste|charg[ée]|associat|cadre\s|[cd][teogs][io]?\b)"
    r"|\b(informatique|t[ée]l[ée]com\w*|anonyme|soci[ée]t[ée]|service|syst[èe]mes?|conf[ée]rences?|cours|sarl|r[ée]seaux?|it)\b"
    r"|\b(obtention|dipl[ôo]me|[ée]cole|universit[ée]|polytechnique|mention|master|ing[ée]nieurs?|enspd|dedicaces?|d[ée]dicaces?)\b",
    re.IGNORECASE,
)
# Titres mal lus ou espacés : « M: », « Dr, », « Di. », « D r », précédés parfois d'un signe parasite.
TITRE_OCR = re.compile(
    r"^\W{0,3}(pr|dr|prof|ing|mme|mlle|mr|m)\s*[,:;.]+\s*(?=[A-ZÀ-Ý])|^\W{0,3}(d\s?[ri]|p\s?r)[.,]?\s+(?=[A-ZÀ-Ý])",
    re.IGNORECASE,
)
SIGNES_PARASITES = re.compile(r"[|=*_~\\<>^•■□]+")
# « Encadreur école : Dr EXEMPLE » : libellé suivi d'un qualificatif quelconque, puis du nom sur la même ligne (D26).
LIBELLE_QUALIFIE = re.compile(r"^\W*(co-?)?enc ?adr[^\W\d_]*(\s+[^\W\d_]+){1,3}\s*:\s*(?=\S)", re.IGNORECASE)
DEBUT_STAGE = re.compile(r"\s(\S{1,3}[eé]?ctu\S{0,3}|\w{6,9})\s+du\s+\d{1,2}\s*(er)?\s*[^\W\d_]+.*$", re.IGNORECASE)
LIBELLE_THEME_SEUL = re.compile(r"^(TH[EÈÉÊ]ME|SUJET)\s+(?=[A-ZÀ-Ý0-9«\"])")


def cle(texte: str) -> str:
    simple = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in simple if not unicodedata.combining(c))


def theme(brut: str) -> str:
    texte = espaces(SIGNES_PARASITES.sub(" ", brut))
    texte = DEBUT_STAGE.sub("", texte)
    texte = LIBELLE_THEME_SEUL.sub("", normaliser_theme(texte))
    # Débris de l'OCR en fin de zone : jetons sans lettre ni chiffre.
    jetons = texte.split()
    while jetons and not re.search(r"\w", jetons[-1]):
        jetons.pop()
    # Guillemet ouvrant isolé, laissé par un cadre.
    return espaces(" ".join(jetons)).strip(" :;").lstrip("\"'‘’“”`" if texte.count('"') == 1 else "")


def _est_fonction(texte: str) -> bool:
    return bool(FONCTION.search(texte) or FONCTION_AJOUT.search(texte))


def _nom(texte: str) -> tuple[str, bool]:
    """Nom sans titre ni ponctuation, et présence d'un titre."""
    depart = texte = TITRE_OCR.sub("M. ", texte)
    while (court := TITRE.sub("", texte, count=1)) != texte:
        texte = court
    nom = re.sub(r"\([^)]*\)", " ", texte.split(",")[0])
    return espaces(nom).strip(BORDS), texte != depart


def _mots(nom: str) -> list[str]:
    return [m for m in nom.split() if len(re.findall(r"[^\W\d_]", m)) >= 2]


def _nom_plausible(nom: str, titre: bool) -> bool:
    mots = _mots(nom)
    if not mots or len(nom) < 3 or any(c.isdigit() for c in nom):
        return False
    majuscules = sum(m[0].isupper() for m in mots)
    return majuscules == len(mots) and (len(mots) > 1 or titre or nom.isupper())


def _suite_de_nom(nom: str) -> bool:
    """Fin d'un nom coupé à la ligne : un à trois mots, tous avec une capitale, sans fonction."""
    mots = nom.split()
    return 0 < len(mots) <= 3 and all(m[0].isupper() and m.replace("-", "").replace(".", "").isalpha() for m in mots)


def personnes_par_colonnes(colonnes: list[list[str]], encadrants: bool) -> list[str]:
    """Une valeur par personne. ``colonnes`` : lignes de chaque colonne de la zone, de haut en bas."""
    noms: list[str] = []
    for lignes in colonnes:
        noms += _personnes_colonne(lignes, encadrants)
    vus: dict[str, str] = {}
    for nom in noms:
        vus.setdefault(" ".join(sorted(re.findall(r"[a-z]+", cle(nom)))), nom)
    return list(vus.values())


def _personnes_colonne(lignes: list[str], encadrants: bool) -> list[str]:
    noms: list[str] = []
    titree = any(_nom(espaces(x))[1] for x in lignes)
    # « tete » : première ligne de la colonne ou ligne qui suit un libellé ; « nom » : la ligne précédente ouvre une personne.
    etat = "tete"
    for ligne in lignes:
        ligne = espaces(SIGNES_PARASITES.sub(" ", ligne))
        if encadrants and LIBELLE_QUALIFIE.match(ligne):
            ligne, etat = LIBELLE_QUALIFIE.sub("", ligne, count=1), "tete"
        ligne = LIBELLE_PERSONNE.sub("", ligne, count=1)
        if encadrants and RESTE_LIBELLE.search(ligne) and not _nom(ligne)[1]:
            etat = "tete"
            continue
        ligne = MATRICULE.sub(" ", ligne)
        for morceau in SEPARATEURS.split(ligne):
            nom, titre = _nom(espaces(morceau))
            if not nom or not _mots(nom):
                continue
            if _est_fonction(nom):
                etat = "fonction"
            elif encadrants and not titre and etat == "nom" and _suite_de_nom(nom):
                noms[-1] += " " + nom
                etat = "complet"
            elif _nom_plausible(nom, titre) and (titre or not encadrants or etat == "tete" or not titree):
                noms.append(nom)
                etat = "nom"
            else:
                etat = "fonction"
    return noms
