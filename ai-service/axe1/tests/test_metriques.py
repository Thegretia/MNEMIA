import pytest

from commun.metriques import (
    champ_exact,
    choisir_seuil,
    iou,
    metriques_binaires,
    precision_moyenne,
    taux_erreur_caracteres,
    taux_erreur_mots,
)


def test_iou() -> None:
    assert iou([0, 0, 10, 10], [0, 0, 10, 10]) == pytest.approx(1.0)
    assert iou([0, 0, 10, 10], [5, 0, 15, 10]) == pytest.approx(50 / 150)
    assert iou([0, 0, 1, 1], [2, 2, 3, 3]) == 0.0


def test_precision_moyenne_parfaite_et_avec_faux_positif() -> None:
    verites = {"a": [[0, 0, 10, 10]], "b": [[0, 0, 10, 10]]}
    parfait = [("a", 0.9, [0, 0, 10, 10]), ("b", 0.8, [0, 0, 10, 10])]
    assert precision_moyenne(verites, parfait) == pytest.approx(1.0)
    # Faux positif le plus confiant : précisions 1/2 puis 2/3 ; l'interpolation retient 2/3 partout.
    avec_fp = [("a", 0.95, [50, 50, 60, 60]), *parfait]
    assert precision_moyenne(verites, avec_fp) == pytest.approx(2 / 3)


def test_doublon_de_detection_compte_comme_faux_positif() -> None:
    verites = {"a": [[0, 0, 10, 10]]}
    preds = [("a", 0.9, [0, 0, 10, 10]), ("a", 0.8, [0, 0, 10, 10])]
    assert precision_moyenne(verites, preds) == pytest.approx(1.0)


def test_metriques_binaires() -> None:
    m = metriques_binaires([1, 1, 0, 0], [1, 0, 1, 0])
    assert (m.vp, m.fn, m.fp, m.vn) == (1, 1, 1, 1)
    assert m.rappel == pytest.approx(0.5)


def test_choisir_seuil_atteint_le_rappel() -> None:
    scores = [0.9, 0.8, 0.7, 0.6, 0.2, 0.1]
    y = [1, 1, 1, 1, 0, 0]
    seuil = choisir_seuil(scores, y, 0.75)
    rappel = sum(s >= seuil for s, v in zip(scores, y, strict=True) if v == 1) / 4
    assert rappel == 1.0
    assert seuil == pytest.approx(0.4)


def test_choisir_seuil_sous_contrainte_de_rappel() -> None:
    scores = [0.9, 0.8, 0.7, 0.6, 0.5, 0.1]
    y = [1, 0, 1, 1, 0, 1]
    seuil = choisir_seuil(scores, y, 0.75)
    assert seuil == pytest.approx(0.55)


def test_taux_erreur() -> None:
    assert taux_erreur_caracteres("abcd", "abcd") == 0.0
    assert taux_erreur_caracteres("abcd", "abxd") == pytest.approx(0.25)
    assert taux_erreur_mots("le chat dort", "le chien dort") == pytest.approx(1 / 3)
    assert taux_erreur_caracteres("", "") == 0.0


def test_champ_exact() -> None:
    assert champ_exact("Titre  du\nmémoire", "Titre du mémoire")
    assert not champ_exact("Titre", "titre")
    assert champ_exact(["A B", "C D"], ["A B", "C D"])
    assert not champ_exact(["A B", "C D"], ["C D", "A B"])
    assert champ_exact([], [])
