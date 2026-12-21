import numpy as np
import pytest

from commun.statistiques import bootstrap_ic, mcnemar_exact, permutation_signes, resumer, t_corrige_nadeau_bengio, wilcoxon_apparie


def test_resumer_intervalle_contient_la_moyenne() -> None:
    r = resumer([1.0, 2.0, 3.0, 4.0])
    assert r.n == 4
    assert r.moyenne == pytest.approx(2.5)
    assert r.ic_bas < 2.5 < r.ic_haut


def test_t_corrige_plus_conservateur_que_le_t_naif() -> None:
    d = [0.02, 0.03, 0.01, 0.025, 0.015]
    _, p_corrige = t_corrige_nadeau_bengio(d, n_entrainement=4, n_test=1)
    _, p_naif = t_corrige_nadeau_bengio(d, n_entrainement=10**9, n_test=1)
    assert p_corrige > p_naif


def test_t_corrige_differences_nulles() -> None:
    assert t_corrige_nadeau_bengio([0.0, 0.0, 0.0], 4, 1) == (0.0, 1.0)


def test_mcnemar_paires_discordantes() -> None:
    a = [True] * 10 + [False] * 2
    b = [False] * 10 + [True] * 2
    seul_a, seul_b, p = mcnemar_exact(a, b)
    assert (seul_a, seul_b) == (10, 2)
    assert p < 0.05


def test_wilcoxon_unilateral_suit_le_sens() -> None:
    a = np.linspace(0.0, 0.1, 20)
    b = a + 0.05
    assert wilcoxon_apparie(a, b, alternative="less") < 0.05
    assert wilcoxon_apparie(b, a, alternative="less") > 0.5


def test_permutation_detecte_un_echec_rare_et_grave() -> None:
    reference = [0.0] * 30 + [1.0] * 5
    variante = [0.01] * 35
    assert permutation_signes(variante, reference) < 0.05


def test_bootstrap_ic_ordonne() -> None:
    valeurs = np.arange(100, dtype=float)
    bas, haut = bootstrap_ic(lambda i: float(valeurs[i].mean()), 100, repetitions=200)
    assert bas < 49.5 < haut
