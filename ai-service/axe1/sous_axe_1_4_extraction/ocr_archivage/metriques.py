"""Mesures d'erreur de l'OCR et incertitude par rééchantillonnage des documents."""
from __future__ import annotations

import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from scipy import stats


def normaliser_texte(texte: str) -> str:
    """Forme canonique Unicode et espaces réduits, pour comparer sans bruit typographique."""
    forme = unicodedata.normalize("NFC", texte)
    return re.sub(r"\s+", " ", forme).strip()


def distance_edition(reference: Sequence[str], hypothese: Sequence[str]) -> int:
    """Distance de Levenshtein entre deux séquences (caractères ou mots)."""
    if not reference:
        return len(hypothese)
    precedente = list(range(len(hypothese) + 1))
    for i, element_ref in enumerate(reference, start=1):
        courante = [i]
        for j, element_hyp in enumerate(hypothese, start=1):
            cout = 0 if element_ref == element_hyp else 1
            courante.append(
                min(precedente[j] + 1, courante[j - 1] + 1, precedente[j - 1] + cout)
            )
        precedente = courante
    return precedente[-1]


@dataclass(frozen=True)
class ErreurDocument:
    """Erreurs cumulées d'un document : numérateur et dénominateur du taux."""

    erreurs: int
    longueur_reference: int

    @property
    def taux(self) -> float:
        return self.erreurs / max(self.longueur_reference, 1)


def erreur_caracteres(reference: str, hypothese: str) -> ErreurDocument:
    ref, hyp = normaliser_texte(reference), normaliser_texte(hypothese)
    return ErreurDocument(distance_edition(list(ref), list(hyp)), len(ref))


def erreur_mots(reference: str, hypothese: str) -> ErreurDocument:
    ref, hyp = normaliser_texte(reference).split(), normaliser_texte(hypothese).split()
    return ErreurDocument(distance_edition(ref, hyp), len(ref))


@dataclass(frozen=True)
class TauxAvecIntervalle:
    taux: float
    borne_basse: float
    borne_haute: float
    nombre_documents: int


def taux_global_avec_intervalle(
    erreurs: Sequence[ErreurDocument],
    repetitions: int,
    niveau_confiance: float,
    graine: int,
) -> TauxAvecIntervalle:
    """Taux global (somme des erreurs sur somme des longueurs) et intervalle bootstrap.

    Le rééchantillonnage porte sur les documents et non sur les pages ou les
    caractères, car les erreurs d'un même document ne sont pas indépendantes.
    """
    numerateurs = np.array([e.erreurs for e in erreurs], dtype=float)
    denominateurs = np.array([max(e.longueur_reference, 1) for e in erreurs], dtype=float)
    taux = float(numerateurs.sum() / denominateurs.sum())
    generateur = np.random.default_rng(graine)
    indices = generateur.integers(0, len(erreurs), size=(repetitions, len(erreurs)))
    taux_repetes = numerateurs[indices].sum(axis=1) / denominateurs[indices].sum(axis=1)
    marge = (1.0 - niveau_confiance) / 2.0
    basse, haute = np.quantile(taux_repetes, [marge, 1.0 - marge])
    return TauxAvecIntervalle(taux, float(basse), float(haute), len(erreurs))


def comparer_par_paires(taux_a: Sequence[float], taux_b: Sequence[float]) -> float:
    """Valeur p du test de Wilcoxon apparié entre deux systèmes sur les mêmes documents."""
    differences = np.asarray(taux_a, dtype=float) - np.asarray(taux_b, dtype=float)
    if not np.any(differences):
        return 1.0
    return float(stats.wilcoxon(differences).pvalue)
