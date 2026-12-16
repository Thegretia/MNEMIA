"""Métriques de classification, de détection (AP à IoU 0,5) et de reconnaissance de texte."""

from __future__ import annotations

import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from rapidfuzz.distance import Levenshtein


@dataclass(frozen=True)
class MetriquesBinaires:
    rappel: float
    precision: float
    f1: float
    exactitude: float
    vp: int
    fp: int
    fn: int
    vn: int


def metriques_binaires(y_vrai: Sequence[int], y_predit: Sequence[int]) -> MetriquesBinaires:
    """Classe positive : 1 (mémoire)."""
    v = np.asarray(y_vrai, dtype=int)
    p = np.asarray(y_predit, dtype=int)
    vp = int(np.sum((v == 1) & (p == 1)))
    fp = int(np.sum((v == 0) & (p == 1)))
    fn = int(np.sum((v == 1) & (p == 0)))
    vn = int(np.sum((v == 0) & (p == 0)))
    rappel = vp / (vp + fn) if vp + fn else 0.0
    precision = vp / (vp + fp) if vp + fp else 0.0
    f1 = 2 * rappel * precision / (rappel + precision) if rappel + precision else 0.0
    return MetriquesBinaires(rappel, precision, f1, (vp + vn) / max(len(v), 1), vp, fp, fn, vn)


def choisir_seuil(scores: Sequence[float], y_vrai: Sequence[int], rappel_cible: float) -> float:
    """Plus haut seuil dont le rappel atteint la cible : il maximise la précision sous contrainte."""
    s = np.asarray(scores, dtype=float)
    v = np.asarray(y_vrai, dtype=int)
    positifs = np.sort(s[v == 1])[::-1]
    if positifs.size == 0:
        return 0.5
    rang = int(np.ceil(rappel_cible * positifs.size)) - 1
    return float(positifs[max(rang, 0)])


def iou(a: Sequence[float], b: Sequence[float]) -> float:
    ix0, iy0 = max(a[0], b[0]), max(a[1], b[1])
    ix1, iy1 = min(a[2], b[2]), min(a[3], b[3])
    inter = max(0.0, ix1 - ix0) * max(0.0, iy1 - iy0)
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def precision_moyenne(
    verites: dict[str, list[list[float]]],
    predictions: list[tuple[str, float, list[float]]],
    seuil_iou: float = 0.5,
) -> float:
    """AP d'une classe, interpolation sur tous les points (PASCAL VOC à partir de 2010).

    ``verites`` associe un identifiant d'image à ses boîtes vraies ;
    ``predictions`` contient des triplets (image, confiance, boîte).
    """
    total_vrais = sum(len(b) for b in verites.values())
    if total_vrais == 0:
        return float("nan")
    deja_apparie = {cle: np.zeros(len(b), dtype=bool) for cle, b in verites.items()}
    ordre = sorted(predictions, key=lambda p: -p[1])
    vp = np.zeros(len(ordre))
    for i, (image, _, boite) in enumerate(ordre):
        candidats = verites.get(image, [])
        if not candidats:
            continue
        recouvrements = [iou(boite, c) for c in candidats]
        meilleur = int(np.argmax(recouvrements))
        if recouvrements[meilleur] >= seuil_iou and not deja_apparie[image][meilleur]:
            vp[i] = 1
            deja_apparie[image][meilleur] = True
    cumul_vp = np.cumsum(vp)
    cumul_fp = np.cumsum(1 - vp)
    rappels = cumul_vp / total_vrais
    precisions = cumul_vp / np.maximum(cumul_vp + cumul_fp, 1e-12)
    r = np.concatenate([[0.0], rappels, [1.0]])
    p = np.concatenate([[0.0], precisions, [0.0]])
    for i in range(p.size - 2, -1, -1):
        p[i] = max(p[i], p[i + 1])
    pas = np.where(r[1:] != r[:-1])[0]
    return float(np.sum((r[pas + 1] - r[pas]) * p[pas + 1]))


def normaliser_comparaison(texte: str) -> str:
    """Forme canonique pour comparer deux chaînes : NFC et espaces réduits, casse conservée."""
    return " ".join(unicodedata.normalize("NFC", texte).split())


def taux_erreur_caracteres(reference: str, hypothese: str) -> float:
    ref = normaliser_comparaison(reference)
    hyp = normaliser_comparaison(hypothese)
    if not ref:
        return 0.0 if not hyp else 1.0
    return Levenshtein.distance(ref, hyp) / len(ref)


def taux_erreur_mots(reference: str, hypothese: str) -> float:
    ref = normaliser_comparaison(reference).split()
    hyp = normaliser_comparaison(hypothese).split()
    if not ref:
        return 0.0 if not hyp else 1.0
    return Levenshtein.distance(ref, hyp) / len(ref)


def champ_exact(reference: str | list[str], valeur: str | list[str]) -> bool:
    """Égalité exacte après normalisation des espaces ; les listes sont comparées dans l'ordre."""
    if isinstance(reference, list) or isinstance(valeur, list):
        ref_liste = reference if isinstance(reference, list) else [reference]
        val_liste = valeur if isinstance(valeur, list) else [valeur]
        return [normaliser_comparaison(x) for x in ref_liste if x.strip()] == [
            normaliser_comparaison(x) for x in val_liste if x.strip()
        ]
    return normaliser_comparaison(reference) == normaliser_comparaison(valeur)
