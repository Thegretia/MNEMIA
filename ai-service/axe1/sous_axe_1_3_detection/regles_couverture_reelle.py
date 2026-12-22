"""Règles de mise en page pour les vraies couvertures, et combinaison avec YOLO (version v1.1.0).

``HeuristiqueMiseEnPage`` (v0.5.0 et v1.0.0) est figée : elle a été écrite pour le corpus synthétique et reste celle de
la recette. ``HeuristiqueLibelles`` ajoute ce que montrent les vraies couvertures :

- thème annoncé par « THEME : » ou « SUJET : », sinon titre en plus grands caractères ;
- auteurs annoncés par « Par », « Rédigé par », « NOMS ET PRENOMS : », valeur parfois sur la ligne du libellé ;
- plusieurs colonnes d'encadrants (« Encadrants académiques », « Encadrant professionnel ») réunies en une zone ;
- année écrite « Année académique : 2024 - 2025 », parfois coupée par l'OCR après la première année.

Chaque boîte porte son ``ancrage`` : ``libelle`` quand un libellé l'annonce, ``annee_lue`` quand la ligne contient une
année lisible, ``position`` sinon. ``DetecteurCombine`` s'en sert, classe par classe :

1. zone prouvée par le texte (``libelle`` ou ``annee_lue``) : elle l'emporte ;
2. zone trouvée par position : gardée, sauf si YOLO désigne un autre endroit avec une confiance d'au moins 0,5 ;
3. zone que les règles ne trouvent pas : YOLO, à partir de sa confiance minimale (0,25).

Sans poids YOLO, la chaîne garde l'heuristique seule.
"""

from __future__ import annotations

import re
from typing import Any

from sous_axe_1_3_detection.detecteurs import (
    RE_ENTETE,
    RE_MENTION,
    DetecteurYOLO,
    HeuristiqueMiseEnPage,
    Ligne,
    _boite,
    _union,
    meilleure_par_classe,
)
from sous_axe_1_3_detection.donnees_detection import Couverture

QUALIFICATIF = r"( (academiques?|professionnel(le)?s?|scientifiques?|universitaires?|industriels?|de stage))?"
DEUX_POINTS = r"\s*[:;.\-]?\s*"
LIBELLE_THEME = re.compile(r"^(theme|sujet|intitule|titre)( (du|de) (memoire|rapport|stage|projet|travail))?\s*[:;]\s*")
LIBELLE_AUTEURS = re.compile(
    r"^((presente|redige|realise|elabore|ecrit|prepare|soutenu)e?s?( et \w+)?( publiquement)? par\b"
    r"|par\b(?=\s*[:;]|\s*$)|auteurs?\b(?=\s*[:;]|\s*$)|noms?( et | & |/ ?)prenoms?\b|noms?(?=\s*[:;])|etudiante?s?(?=\s*[:;]))"
    + DEUX_POINTS
)
# « Par NOM Prénom » : la casse distingue ce libellé d'un titre qui se poursuit par « par méthodes… ».
PAR_NOM = re.compile(r"^(Par|PAR)\s+(?=(M\.|Mr?\b|Mme|Mlle|[A-ZÀ-Ý]{2,}\s+[A-ZÀ-Ý]|[A-ZÀ-Ý][\w'’-]+\s+[A-ZÀ-Ý]))")
LIBELLE_ENCADRANTS = re.compile(
    r"^(sous (la |l.)?(direction|supervision|encadrement)( academique| professionnelle?)?( de| du)?( :)?"
    rf"|(co-?)?encadr(ant|ante|eur|euse|ement|e)s?( par)?{QUALIFICATIF}"
    rf"|(co-?)?(directeur|directrice|superviseure?)s?{QUALIFICATIF}( (de|du) (memoire|stage|rapport|recherche|these))?"
    r"|maitre de stage)" + DEUX_POINTS
)
DATE_STAGE = re.compile(r"^(du |effectue|stage|periode)")
LIBELLE_ANNEE = re.compile(r"annee( (academique|universitaire|scolaire|de soutenance))\b")
ANNEE = re.compile(r"(?<![0-9])(19|20)[0-9]{2}(?![0-9])")
# Lignes qui ferment un thème : stage, mention de diplôme, soutenance.
FIN_THEME = re.compile(
    r"^(effectue|stage |du \d|periode|memoire |rapport |en vue |pour l.obtention|presente|soutenu|option|filiere|specialite)"
)
# Une zone de valeur s'arrête au premier écart vertical supérieur à ce nombre de hauteurs de ligne.
ECART_MAX = 2.2
# Zone d'année où l'OCR n'a lu qu'une année : largeur ajoutée à droite, en caractères, pour « - 2025 ».
CARACTERES_AJOUTES = 9
CLES_LIBELLES = (LIBELLE_AUTEURS, LIBELLE_ENCADRANTS, LIBELLE_THEME)


def _fin_libelle(ligne: Ligne, libelle: re.Pattern[str]) -> int:
    """Position qui suit le libellé dans la ligne, 0 s'il n'y est pas."""
    trouve = libelle.search(ligne.cle)
    if trouve is None and libelle is LIBELLE_AUTEURS:
        trouve = PAR_NOM.search(ligne.texte.strip())
    return trouve.end() if trouve else 0


def _valeur_en_ligne(ligne: Ligne, libelle: re.Pattern[str]) -> Ligne | None:
    """Partie d'une ligne située après son libellé ; None si la ligne ne porte que le libellé.

    La position horizontale est estimée au prorata des caractères : la boîte sert à recadrer, pas à mesurer."""
    fin = _fin_libelle(ligne, libelle)
    if len(ligne.cle[fin:].strip(" :;.-")) < 3:
        return None
    x0, y0, x1, y1 = ligne.boite
    part = fin / max(len(ligne.cle), 1)
    return Ligne(ligne.texte[fin:].strip(), [x0 + part * (x1 - x0), y0, x1, y1])


def _est_libelle(ligne: Ligne) -> bool:
    return any(_fin_libelle(ligne, motif) for motif in CLES_LIBELLES) or bool(LIBELLE_ANNEE.search(ligne.cle))


def _meme_colonne(libelle: Ligne, ligne: Ligne, largeur: float) -> bool:
    commun = min(libelle.boite[2], ligne.boite[2]) - max(libelle.boite[0], ligne.boite[0])
    proche = (
        abs(ligne.boite[0] - libelle.boite[0]) < 0.05 * largeur
        or abs(ligne.boite[2] - libelle.boite[2]) < 0.03 * largeur
        or abs(ligne.centre_x - libelle.centre_x) < 0.12 * largeur
    )
    return commun > 0 and (proche or commun > 0.5 * (ligne.boite[2] - ligne.boite[0]))


def valeurs_du_libelle(libelle: Ligne, motif: re.Pattern[str], lignes: list[Ligne], largeur: float) -> list[Ligne]:
    """Valeur sur la ligne du libellé, puis lignes de la même colonne jusqu'à un libellé ou un grand écart."""
    en_ligne = _valeur_en_ligne(libelle, motif)
    dessous = [x for x in lignes if x.boite[1] > libelle.boite[1] + 0.5 * libelle.hauteur]

    def suite(candidates: list[Ligne]) -> list[Ligne]:
        retenues, bas = [], libelle.boite[3]
        for ligne in candidates:
            if _est_libelle(ligne) or ligne.boite[1] - bas > ECART_MAX * max(ligne.hauteur, libelle.hauteur, 1.0):
                break
            retenues.append(ligne)
            bas = max(bas, ligne.boite[3])
        return retenues

    valeurs = suite([x for x in dessous if _meme_colonne(libelle, x, largeur)])
    if en_ligne is None and not valeurs:
        # Libellé centré au-dessus de deux colonnes : on prend tout ce qui le suit.
        valeurs = suite(dessous)
    return ([en_ligne] if en_ligne else []) + valeurs


def _annee(lignes: list[Ligne], hauteur: float, largeur: float) -> tuple[list[float] | None, str]:
    annoncees = [x for x in lignes if LIBELLE_ANNEE.search(x.cle) and x.boite[1] > 0.4 * hauteur]
    # Les dates de stage ne sont jamais une année de soutenance ; « Soutenu le… » ne sert qu'à défaut d'autre année.
    possibles = [x for x in lignes if ANNEE.search(x.cle) and x.boite[1] > 0.5 * hauteur and not DATE_STAGE.search(x.cle)]
    possibles.sort(key=lambda x: "soutenu" not in x.cle)
    choisie = annoncees[-1] if annoncees else (possibles[-1] if possibles else None)
    if choisie is None:
        return None, "position"
    milieu = (choisie.boite[1] + choisie.boite[3]) / 2
    # Morceaux de la même rangée (« 2024 », « - 2025 ») et, sous un libellé sans valeur, la ligne qui suit.
    rangee = [
        x
        for x in lignes
        if x.boite[1] <= milieu <= x.boite[3]
        and re.search(r"[0-9]{2}", x.cle)
        and x.boite[0] - choisie.boite[2] < 0.12 * largeur
        and choisie.boite[0] - x.boite[2] < 0.12 * largeur
    ]
    groupe = [choisie, *(x for x in rangee if x is not choisie)]
    if not any(ANNEE.search(x.cle) for x in groupe):
        groupe += [x for x in possibles if 0 < x.boite[1] - choisie.boite[1] < 3 * choisie.hauteur][:1]
    if not any(ANNEE.search(x.cle) for x in groupe):
        return None, "position"
    boite = _union(groupe, 0.0)
    texte = " ".join(x.cle for x in groupe)
    if annoncees and len(ANNEE.findall(texte)) == 1:
        largeur_caractere = (choisie.boite[2] - choisie.boite[0]) / max(len(choisie.texte), 1)
        boite[2] = min(largeur, boite[2] + CARACTERES_AJOUTES * largeur_caractere)
    return boite, "libelle" if annoncees else "annee_lue"


def _theme(lignes: list[Ligne], largeur: float) -> tuple[list[Ligne], str]:
    for ligne in lignes:
        if LIBELLE_THEME.search(ligne.cle):
            valeurs: list[Ligne] = []
            for valeur in valeurs_du_libelle(ligne, LIBELLE_THEME, lignes, largeur):
                if valeurs and FIN_THEME.search(valeur.cle):
                    break
                valeurs.append(valeur)
            if valeurs:
                return valeurs, "libelle"
    premier = next(
        (i for i, x in enumerate(lignes) if _fin_libelle(x, LIBELLE_AUTEURS) or _fin_libelle(x, LIBELLE_ENCADRANTS)), len(lignes)
    )
    suites: list[list[int]] = []
    for i in range(premier):
        cle = lignes[i].cle
        if RE_ENTETE.search(cle) or RE_MENTION.search(cle) or FIN_THEME.search(cle) or len(cle) <= 3:
            continue
        if suites and i == suites[-1][-1] + 1:
            suites[-1].append(i)
        else:
            suites.append([i])
    if not suites:
        return [], "position"
    meilleure = max(suites, key=lambda s: sum(lignes[i].hauteur for i in s) / len(s))
    return [lignes[i] for i in meilleure], "position"


def zones_par_libelles(lignes: list[Ligne], largeur: float, hauteur: float, marge: float) -> list[dict[str, Any]]:
    lignes = sorted(lignes, key=lambda x: (x.boite[1], x.boite[0]))
    zones: list[dict[str, Any]] = []

    def ajouter(classe: str, boite: list[float], ancrage: str) -> None:
        bornee = [max(0.0, boite[0]), max(0.0, boite[1]), min(largeur, boite[2]), min(hauteur, boite[3])]
        zones.append({**_boite(classe, bornee, 1.0), "ancrage": ancrage})

    for classe, motif in (("AUTEURS", LIBELLE_AUTEURS), ("ENCADRANTS", LIBELLE_ENCADRANTS)):
        valeurs: list[Ligne] = []
        for libelle in (x for x in lignes if _fin_libelle(x, motif)):
            valeurs += valeurs_du_libelle(libelle, motif, lignes, largeur)
            if classe == "AUTEURS" and valeurs:
                break
        if valeurs:
            ajouter(classe, _union(valeurs, marge), "libelle")
    boite_annee, ancrage = _annee(lignes, hauteur, largeur)
    if boite_annee is not None:
        ajouter("ANNEE", [boite_annee[0] - marge, boite_annee[1] - marge, boite_annee[2] + marge, boite_annee[3] + marge], ancrage)
    theme, ancrage = _theme(lignes, largeur)
    if theme:
        ajouter("THEME", _union(theme, marge), ancrage)
    return zones


class HeuristiqueLibelles(HeuristiqueMiseEnPage):
    nom = "heuristique_libelles"

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
        return zones_par_libelles(self.lignes(couverture), couverture.largeur, couverture.hauteur, self.marge)


def meme_endroit(a: dict[str, Any], b: dict[str, Any], part: float = 0.5) -> bool:
    """Vrai si l'intersection couvre au moins ``part`` de la plus petite des deux boîtes."""
    largeur = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    hauteur = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    aires = [(z["x1"] - z["x0"]) * (z["y1"] - z["y0"]) for z in (a, b)]
    return bool(largeur > 0 and hauteur > 0 and largeur * hauteur >= part * min(aires))


class DetecteurCombine:
    """Une boîte par classe : libellé d'abord, YOLO pour arbitrer le reste. ``yolo`` vaut None sans poids."""

    PREUVES = ("libelle", "annee_lue")
    # Contredire une règle demande plus de confiance que combler un manque.
    CONFIANCE_CONTRADICTION = 0.5

    def __init__(self, heuristique: HeuristiqueLibelles, yolo: DetecteurYOLO | None, confiance_yolo: float = 0.25) -> None:
        self.heuristique, self.yolo, self.confiance_yolo = heuristique, yolo, confiance_yolo
        self.nom = f"{heuristique.nom}+{yolo.nom}" if yolo else heuristique.nom

    def ajuster(self, couvertures: list[Couverture]) -> None:
        """Rien à apprendre ici : les poids YOLO sont figés."""

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
        regles = {b["classe"]: b for b in self.heuristique.predire(couverture)}
        apprises = {b["classe"]: b for b in meilleure_par_classe(self.yolo.predire(couverture), self.confiance_yolo)} if self.yolo else {}
        retenues = []
        for classe in dict.fromkeys([*regles, *apprises]):
            regle, apprise = regles.get(classe), apprises.get(classe)
            contredite = (
                regle is not None
                and apprise is not None
                and regle["ancrage"] not in self.PREUVES
                and apprise["confiance"] >= self.CONFIANCE_CONTRADICTION
                and not meme_endroit(regle, apprise)
            )
            if regle is not None and not contredite:
                retenues.append(regle)
            elif apprise is not None:
                retenues.append({**apprise, "ancrage": "yolo"})
        return retenues
