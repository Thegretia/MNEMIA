"""Resserrage d'une boîte tracée à la main sur le texte qu'elle contient (étapes 18 à 20 de TCHATCHOUANG Aelle).

Une personne trace un rectangle large ; ``resserrer`` le réduit aux pixels d'encre, avec une marge, sans jamais
dépasser le tracé et sans utiliser le modèle. Le texte clair sur fond sombre est accepté, les traits continus
(cadres, soulignements) sont ignorés, et une alerte signale les cas à relire : texte coupé par le bord, plusieurs
blocs, forte réduction. ``zone_encadrants`` applique la règle « une seule boîte par zone » : le rectangle qui
englobe les blocs, sauf s'il recouvrait une autre classe.
"""

from __future__ import annotations

from collections.abc import Sequence
from itertools import pairwise

import numpy as np

from commun.metriques import iou

LARGEUR_REF = 1240
CONTRASTE_MIN = 80
MARGE_REF = 6
ECART_BLOCS_REF = 60
ENCRE_MIN = 20
SEUIL_RECOUVREMENT = 0.02
Boite = tuple[float, float, float, float]


def _suites(profil: np.ndarray, seuil: int, duree_min: int) -> list[tuple[int, int]]:
    """Suites d'au moins ``duree_min`` valeurs consécutives supérieures ou égales au seuil : (début, fin exclue)."""
    bornes = np.flatnonzero(np.diff(np.r_[0, (profil >= seuil).astype(np.int8), 0]))
    return [(int(a), int(b)) for a, b in zip(bornes[::2], bornes[1::2], strict=True) if b - a >= duree_min]


def _continue_dehors(dedans: np.ndarray, dehors: np.ndarray, seuil: float) -> bool:
    """Vrai si l'encre du bord intérieur se prolonge dans la bande juste à l'extérieur du tracé."""
    if not dehors.size:
        return False
    proche = (dehors < seuil).any(axis=0)
    proche = proche | np.r_[proche[1:], False] | np.r_[False, proche[:-1]]
    return int((dedans & proche).sum()) >= 3


def resserrer(gris: np.ndarray, trace: Sequence[float]) -> tuple[Boite, list[str]]:
    """Boîte ajustée au texte et alertes à relire ; le tracé d'origine est rendu si aucun texte n'est trouvé."""
    hauteur, largeur = gris.shape
    echelle = largeur / LARGEUR_REF
    x0, y0 = max(0, round(trace[0])), max(0, round(trace[1]))
    x1, y1 = min(largeur, round(trace[2])), min(hauteur, round(trace[3]))
    origine: Boite = (float(x0), float(y0), float(x1), float(y1))
    if x1 - x0 < 5 or y1 - y0 < 5:
        return origine, ["tracé trop petit"]
    alertes: list[str] = []
    g = gris.astype(np.int16)
    if np.percentile(g[y0:y1, x0:x1], 90) < 120:
        g = 255 - g
        alertes.append("fond sombre : texte clair supposé")
    zone = g[y0:y1, x0:x1]
    seuil = float(np.percentile(zone, 90)) - CONTRASTE_MIN
    encre = zone < seuil
    haut_zone, large_zone = encre.shape
    colonnes_trait = encre.mean(axis=0) >= 0.98 if haut_zone >= 60 * echelle else np.zeros(large_zone, dtype=bool)
    lignes_trait = encre.mean(axis=1) >= 0.98 if large_zone >= 60 * echelle else np.zeros(haut_zone, dtype=bool)
    if colonnes_trait.any() or lignes_trait.any():
        encre[:, colonnes_trait] = False
        encre[lignes_trait, :] = False
        alertes.append("trait continu ignoré (cadre, ligne)")
    lignes = _suites(encre.sum(axis=1), 2, 4) if encre.sum() >= ENCRE_MIN else []
    colonnes = _suites(encre[lignes[0][0] : lignes[-1][1]].sum(axis=0), 2, 3) if lignes else []
    if not colonnes:
        return origine, [*alertes, "aucun texte trouvé"]
    haut, bas, gauche, droite = lignes[0][0], lignes[-1][1], colonnes[0][0], colonnes[-1][1]
    if any(b[0] - a[1] > ECART_BLOCS_REF * echelle for a, b in pairwise(lignes)):
        alertes.append("deux blocs de texte possibles")
    coupures = (
        (haut <= 2, encre[:2].any(axis=0), g[max(0, y0 - 3) : y0, x0:x1], "au-dessus"),
        (bas >= haut_zone - 2, encre[-2:].any(axis=0), g[y1 : y1 + 3, x0:x1], "en dessous"),
        (gauche <= 2, encre[:, :2].any(axis=1), g[y0:y1, max(0, x0 - 3) : x0].T, "à gauche"),
        (droite >= large_zone - 2, encre[:, -2:].any(axis=1), g[y0:y1, x1 : x1 + 3].T, "à droite"),
    )
    alertes += [f"texte coupé {cote}" for au_bord, dedans, dehors, cote in coupures if au_bord and _continue_dehors(dedans, dehors, seuil)]
    marge = round(MARGE_REF * echelle)
    boite: Boite = (
        float(max(x0, x0 + gauche - marge)),
        float(max(y0, y0 + haut - marge)),
        float(min(x1, x0 + droite + marge)),
        float(min(y1, y0 + bas + marge)),
    )
    if iou(np.array(origine), np.array(boite)) < 0.15:
        alertes.append("très forte réduction")
    return boite, alertes


def zone_encadrants(blocs: Sequence[Boite], autres: Sequence[Boite]) -> list[Boite]:
    """Une boîte pour tous les blocs d'encadrants ; blocs laissés séparés si leur union recouvrait une autre classe."""
    if len(blocs) < 2:
        return list(blocs)
    x0, y0 = min(b[0] for b in blocs), min(b[1] for b in blocs)
    x1, y1 = max(b[2] for b in blocs), max(b[3] for b in blocs)
    for a in autres:
        inter = max(0.0, min(x1, a[2]) - max(x0, a[0])) * max(0.0, min(y1, a[3]) - max(y0, a[1]))
        if inter > SEUIL_RECOUVREMENT * (a[2] - a[0]) * (a[3] - a[1]):
            return list(blocs)
    return [(x0, y0, x1, y1)]
