"""Classes des zones et règles de coordonnées des boîtes YOLO (sous-axe 1.3), source unique.

Les quatre classes et leur ordre viennent de ``config/classes.yaml`` (ordre figé, jamais
renuméroté). Les autres fichiers de classes du dépôt doivent donner le même ordre ;
``tests/test_regles_boites.py`` le contrôle. La chaîne YOLO historique nomme la classe 0
« titre » : c'est un alias de « theme », même identifiant.

Format d'une ligne d'étiquette : ``id xc yc w h``, coordonnées normalisées par la largeur et
la hauteur de l'image, centre et taille de la boîte, six décimales.

Règles (protocole v1.1, aligné sur le guide d'annotation 1.1) :
1. identifiant de classe entier dans 0..3 ;
2. quatre nombres finis entre 0 et 1, largeur et hauteur strictement positives ;
3. la boîte reste dans l'image (tolérance d'arrondi 1e-4) ;
4. au plus une boîte par classe et par page ;
5. taille minimale : 4 px de haut et 8 px de large sur la page de référence 1240 x 1754 ;
6. page sans zone (document « autre ») : fichier .txt vide, jamais absent.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from pathlib import Path

import yaml

FICHIER_CLASSES = Path(__file__).resolve().parent / "config" / "classes.yaml"
ALIAS = {"titre": "theme", "thème": "theme"}
TOLERANCE = 1e-4
LARGEUR_REF, HAUTEUR_REF = 1240, 1754
LARGEUR_MIN = 8 / LARGEUR_REF
HAUTEUR_MIN = 4 / HAUTEUR_REF
MARGE_PX = 8
DECIMALES = 6


def charger_classes(fichier: Path = FICHIER_CLASSES) -> list[str]:
    """Liste des noms dans l'ordre des identifiants."""
    noms = yaml.safe_load(fichier.read_text(encoding="utf-8"))["names"]
    if isinstance(noms, dict):
        return [noms[i] for i in sorted(noms)]
    return list(noms)


CLASSES = charger_classes()


def nom_canonique(nom: str) -> str:
    """Nom de classe ramené à la forme du contrat 1.3 (minuscules, alias résolus)."""
    simple = nom.strip().lower()
    return ALIAS.get(simple, simple)


def vers_yolo(x0: float, y0: float, x1: float, y1: float, largeur: int, hauteur: int) -> tuple[float, float, float, float]:
    """Boîte en pixels (coins) vers ``xc yc w h`` normalisés, bornée à l'image."""
    if largeur <= 0 or hauteur <= 0:
        raise ValueError("dimensions d'image invalides")
    x0, x1 = sorted((min(max(x0, 0.0), largeur), min(max(x1, 0.0), largeur)))
    y0, y1 = sorted((min(max(y0, 0.0), hauteur), min(max(y1, 0.0), hauteur)))
    w, h = (x1 - x0) / largeur, (y1 - y0) / hauteur
    if w <= 0 or h <= 0:
        raise ValueError("boîte vide après bornage")
    return tuple(round(v, DECIMALES) for v in ((x0 + x1) / 2 / largeur, (y0 + y1) / 2 / hauteur, w, h))  # type: ignore[return-value]


def depuis_yolo(xc: float, yc: float, w: float, h: float, largeur: int, hauteur: int) -> tuple[float, float, float, float]:
    """``xc yc w h`` normalisés vers les coins en pixels."""
    return ((xc - w / 2) * largeur, (yc - h / 2) * hauteur, (xc + w / 2) * largeur, (yc + h / 2) * hauteur)


def avec_marge(x0: float, y0: float, x1: float, y1: float, largeur: int, hauteur: int) -> tuple[float, float, float, float]:
    """Ajoute la marge du protocole (8 px à 1240 px de large, proportionnelle sinon)."""
    marge = MARGE_PX * largeur / LARGEUR_REF
    return (max(0.0, x0 - marge), max(0.0, y0 - marge), min(float(largeur), x1 + marge), min(float(hauteur), y1 + marge))


def formater_ligne(classe: int, xc: float, yc: float, w: float, h: float) -> str:
    return f"{classe} {xc:.{DECIMALES}f} {yc:.{DECIMALES}f} {w:.{DECIMALES}f} {h:.{DECIMALES}f}"


def verifier_ligne(ligne: str, nb_classes: int = len(CLASSES)) -> tuple[list[str], int | None]:
    """Contrôle une ligne d'étiquette ; renvoie (erreurs, classe ou None)."""
    valeurs = ligne.split()
    if len(valeurs) != 5:
        return [f"5 valeurs attendues, {len(valeurs)} trouvées"], None
    if not valeurs[0].isdecimal() or not 0 <= int(valeurs[0]) < nb_classes:
        return [f"classe inconnue : {valeurs[0]}"], None
    classe = int(valeurs[0])
    try:
        xc, yc, w, h = (float(v) for v in valeurs[1:])
    except ValueError:
        return ["coordonnée qui n'est pas un nombre"], classe
    if not all(math.isfinite(v) and 0 <= v <= 1 for v in (xc, yc, w, h)):
        return ["coordonnée hors de l'intervalle 0 à 1"], classe
    if w <= 0 or h <= 0:
        return ["largeur ou hauteur nulle"], classe
    erreurs = []
    if xc - w / 2 < -TOLERANCE or xc + w / 2 > 1 + TOLERANCE or yc - h / 2 < -TOLERANCE or yc + h / 2 > 1 + TOLERANCE:
        erreurs.append("la boîte dépasse de l'image")
    if w < LARGEUR_MIN or h < HAUTEUR_MIN:
        erreurs.append("boîte trop petite (moins de 8 x 4 px à 1240 x 1754)")
    return erreurs, classe


def verifier_fichier(lignes: Iterable[str], nb_classes: int = len(CLASSES)) -> list[str]:
    """Contrôle toutes les lignes d'un fichier d'étiquettes, dont la règle d'une boîte par classe."""
    erreurs, vues = [], set()
    for numero, ligne in enumerate(lignes, start=1):
        if not ligne.strip():
            continue
        problemes, classe = verifier_ligne(ligne, nb_classes)
        if classe is not None and classe in vues:
            problemes.append(f"deux boîtes pour la classe {CLASSES[classe] if classe < len(CLASSES) else classe}")
        if classe is not None:
            vues.add(classe)
        erreurs += [f"ligne {numero} : {p}" for p in problemes]
    return erreurs
