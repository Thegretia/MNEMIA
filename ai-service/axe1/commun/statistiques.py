"""Résumés statistiques et tests de comparaison par paires.

Le test t corrigé de Nadeau et Bengio (2003) remplace le test t apparié naïf
pour les validations croisées répétées, dont les plis se recouvrent.
"""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt
from scipy import stats

# Les fonctions acceptent indifféremment des listes et des tableaux numpy.
Vecteur = Sequence[float] | npt.NDArray[np.floating]
VecteurEntier = Sequence[int] | Sequence[bool] | npt.NDArray[np.integer] | npt.NDArray[np.bool_]


@dataclass(frozen=True)
class Resume:
    n: int
    moyenne: float
    ecart_type: float
    ic_bas: float
    ic_haut: float


def resumer(valeurs: Vecteur, niveau: float = 0.95) -> Resume:
    """Moyenne, écart-type (ddof = 1) et intervalle de confiance de Student."""
    tableau = np.asarray(valeurs, dtype=float)
    n = int(tableau.size)
    moyenne = float(tableau.mean())
    if n < 2:
        return Resume(n, moyenne, float("nan"), float("nan"), float("nan"))
    ecart = float(tableau.std(ddof=1))
    demi = float(stats.t.ppf(0.5 + niveau / 2, n - 1)) * ecart / math.sqrt(n)
    return Resume(n, moyenne, ecart, moyenne - demi, moyenne + demi)


def t_corrige_nadeau_bengio(differences: Vecteur, n_entrainement: int, n_test: int) -> tuple[float, float]:
    """Test t corrigé pour rééchantillonnage (Nadeau et Bengio, 2003).

    Renvoie la statistique t et la p-valeur bilatérale.
    """
    d = np.asarray(differences, dtype=float)
    k = d.size
    variance = float(d.var(ddof=1))
    if variance == 0.0:
        return (0.0, 1.0) if d.mean() == 0 else (math.inf, 0.0)
    variance_corrigee = (1.0 / k + n_test / n_entrainement) * variance
    t = float(d.mean() / math.sqrt(variance_corrigee))
    p = float(2 * stats.t.sf(abs(t), k - 1))
    return t, p


def wilcoxon_apparie(a: Vecteur, b: Vecteur, alternative: str = "two-sided") -> float:
    """P-valeur du test des rangs signés de Wilcoxon sur a - b ; 1 si toutes les différences sont nulles.

    ``alternative="less"`` teste si a est plus petit que b.
    """
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    if np.allclose(d, 0):
        return 1.0
    return float(stats.wilcoxon(d, zero_method="zsplit", alternative=alternative).pvalue)


def permutation_signes(a: Vecteur, b: Vecteur, repetitions: int = 10000, graine: int = 0) -> float:
    """Test unilatéral par inversion aléatoire des signes : la moyenne de a - b est-elle négative ?

    Sensible à l'amplitude des différences, donc aux échecs rares mais graves,
    contrairement au test des rangs signés.
    """
    d = np.asarray(a, dtype=float) - np.asarray(b, dtype=float)
    observe = d.mean()
    generateur = np.random.default_rng(graine)
    signes = generateur.choice([-1.0, 1.0], size=(repetitions, d.size))
    simulees = (signes * d).mean(axis=1)
    return float((1 + np.sum(simulees <= observe)) / (1 + repetitions))


def mcnemar_exact(correct_a: VecteurEntier, correct_b: VecteurEntier) -> tuple[int, int, float]:
    """Test de McNemar exact sur les paires discordantes. Renvoie (b, c, p)."""
    a = np.asarray(correct_a, dtype=bool)
    b = np.asarray(correct_b, dtype=bool)
    seul_a = int(np.sum(a & ~b))
    seul_b = int(np.sum(~a & b))
    if seul_a + seul_b == 0:
        return seul_a, seul_b, 1.0
    p = float(stats.binomtest(seul_a, seul_a + seul_b, 0.5).pvalue)
    return seul_a, seul_b, p


def bootstrap_ic(
    statistique: Callable[[np.ndarray], float],
    n: int,
    repetitions: int = 2000,
    graine: int = 0,
    niveau: float = 0.95,
) -> tuple[float, float]:
    """Intervalle percentile d'une statistique calculée sur des indices rééchantillonnés."""
    generateur = np.random.default_rng(graine)
    valeurs = []
    for _ in range(repetitions):
        indices = generateur.integers(0, n, size=n)
        valeurs.append(statistique(indices))
    alpha = (1 - niveau) / 2
    return float(np.quantile(valeurs, alpha)), float(np.quantile(valeurs, 1 - alpha))
