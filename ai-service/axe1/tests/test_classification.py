import numpy as np

from sous_axe_1_2_classification.experiences import sous_echantillon
from sous_axe_1_2_classification.modeles import Tokeniseur, creer_modele, normaliser_texte

PARAMETRES = {
    "taille_vocabulaire": 50,
    "dimension_plongement": 8,
    "dimension_cachee": 8,
    "longueur_sequence": 12,
    "epoques_gru": 15,
    "epoques_cnn": 1,
    "lot": 8,
    "taux_apprentissage_gru": 0.02,
    "taux_apprentissage_cnn": 0.01,
}


def _jeu() -> tuple[np.ndarray, list[str], np.ndarray]:
    textes = ["mémoire de master en chimie"] * 12 + ["rapport de stage en entreprise"] * 12
    y = np.array([1] * 12 + [0] * 12)
    images = np.random.default_rng(0).integers(0, 255, size=(24, 32, 24), dtype=np.uint8)
    return images, textes, y


def test_normalisation_conservatrice() -> None:
    assert normaliser_texte("Mémoire, présenté : Master!") == "mémoire présenté master"


def test_tokeniseur_inconnu_et_remplissage() -> None:
    tok = Tokeniseur(10, frequence_min=1).ajuster(["a b a", "b c"])
    codes = tok.encoder(["a z"], 4)
    assert codes[0, 1] == 1 and codes[0, 2] == 0


def test_gru_et_tfidf_apprennent_un_signal_lexical() -> None:
    images, textes, y = _jeu()
    for nom in ("gru", "tfidf_lr"):
        modele = creer_modele(nom, PARAMETRES, 0)
        modele.entrainer(images, textes, y)
        p = modele.predire(images, textes)
        assert p[:12].mean() > p[12:].mean(), nom


def test_mobilenet_produit_des_probabilites() -> None:
    images, textes, y = _jeu()
    modele = creer_modele("mobilenetv3", PARAMETRES, 0)
    modele.entrainer(images, textes, y)
    p = modele.predire(images, textes)
    assert p.shape == (24,) and np.all((p >= 0) & (p <= 1))


def test_sous_echantillon_stratifie() -> None:
    y = np.array([0] * 40 + [1] * 40)
    garde = sous_echantillon(np.arange(80), y, 0.25, 0)
    assert len(garde) == 20 and y[garde].sum() == 10
