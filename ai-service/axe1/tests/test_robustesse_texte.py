"""Robustesse du nettoyage et de la tokenisation sur des textes bruités ou incomplets (J2, MATOUKAM).

Le texte qui entre dans la branche GRU vient de la couche texte des PDF ou de
l'OCR des scans : ligatures, caractères invisibles, accents décomposés,
majuscules, bruit d'OCR, pages vides ou très longues. Chaque test fixe le
comportement attendu sur un de ces cas.
"""

from __future__ import annotations

import numpy as np
import pytest

from sous_axe_1_2_classification.modeles import JETON_INCONNU, JETON_VIDE, Tokeniseur, normaliser_texte

ENTRAINEMENT = [
    "Mémoire de fin d'études présenté par Awa Ngo, encadreur Dr Mbarga, année 2025",
    "Mémoire de master soutenu par Paul Eto, encadrant Pr Fouda, université de Douala",
    "Rapport de stage présenté par Lina Kamga, entreprise Orange Cameroun",
    "Projet tutoré : application mobile, année 2024, université de Douala",
]


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("\ufb01n d\u2019\u00e9tudes", "fin d études"),  # ligature fi et apostrophe typographique
        ("m\u00e9\u00admoire", "mémoire"),  # trait d'union conditionnel
        ("M\u00e9moire\u200b de fin", "mémoire de fin"),  # espace de largeur nulle
        ("me\u0301moire", "mémoire"),  # accent décomposé (NFD)
        ("M\u00c9MOIRE", "mémoire"),
        ("\u0152UVRE", "œuvre"),
        ("ENCADREUR :\tDr\nX", "encadreur dr x"),
        ("Ann\u00e9e acad\u00e9mique 2024/2025", "année académique 2024 2025"),
    ],
)
def test_formes_typographiques_ramenees_au_meme_mot(brut: str, attendu: str) -> None:
    assert normaliser_texte(brut) == attendu


@pytest.mark.parametrize("vide", [None, "", "   ", "\n\t", "\u200b\u00ad", "|||  ---  ..."])
def test_texte_vide_ou_sans_mot(vide: str | None) -> None:
    assert normaliser_texte(vide) == ""


def test_bruit_ocr_ne_fait_pas_perdre_les_mots_lisibles() -> None:
    bruite = "M\u20acMOIRE | pr\u00e9sent\u00e9 par ~ Awa Ngo ## encadreur ; Dr. Mbarga ?? 2025"
    mots = normaliser_texte(bruite).split()
    for mot in ("présenté", "par", "awa", "ngo", "encadreur", "dr", "mbarga", "2025"):
        assert mot in mots
    # Le mot abîmé par l'OCR n'est pas corrigé (règle conservatrice) : il reste deux morceaux.
    assert "mémoire" not in mots


def test_cesure_en_fin_de_ligne_reste_coupee() -> None:
    # Limite connue et voulue : recoller « mé-\nmoire » serait une correction de mot.
    assert normaliser_texte("m\u00e9-\nmoire") == "mé moire"


def test_mots_proteges_jamais_effaces() -> None:
    texte = "Mémoire présenté par X, encadreur Y, encadrant Z, soutenu en 2025, Résumé, Université, Master, Licence, Année"
    mots = set(normaliser_texte(texte).split())
    for mot in ("mémoire", "présenté", "par", "encadreur", "encadrant", "soutenu", "résumé", "université", "master", "licence", "année"):
        assert mot in mots


def test_tokeniseur_appris_sur_entrainement_seulement() -> None:
    tok = Tokeniseur(taille=50, frequence_min=2).ajuster(ENTRAINEMENT)
    assert "mémoire" in tok.index and "université" in tok.index
    assert "orange" not in tok.index  # une seule occurrence
    assert min(tok.index.values()) == 2  # 0 et 1 réservés


def test_encodage_vide_inconnu_et_troncature() -> None:
    tok = Tokeniseur(taille=50, frequence_min=2).ajuster(ENTRAINEMENT)
    sortie = tok.encoder(["", None, "zzzz mémoire", "mémoire " * 500], longueur=8)  # type: ignore[list-item]
    assert sortie.shape == (4, 8) and sortie.dtype == np.int64
    assert (sortie[0] == JETON_VIDE).all() and (sortie[1] == JETON_VIDE).all()
    assert sortie[2, 0] == JETON_INCONNU and sortie[2, 1] == tok.index["mémoire"] and sortie[2, 2] == JETON_VIDE
    assert (sortie[3] == tok.index["mémoire"]).all()


def test_formes_equivalentes_donnent_les_memes_jetons() -> None:
    tok = Tokeniseur(taille=50, frequence_min=2).ajuster(ENTRAINEMENT)
    propre = tok.encoder(["Mémoire de fin d'études"], 10)
    abime = tok.encoder(["ME\u0301MOIRE  de \ufb01n d\u2019\u00e9tudes\u200b"], 10)
    assert (propre == abime).all()


def test_tokeniseur_deterministe_et_restaurable() -> None:
    a = Tokeniseur(taille=50, frequence_min=1).ajuster(ENTRAINEMENT)
    b = Tokeniseur(taille=50, frequence_min=1).ajuster(ENTRAINEMENT)
    assert a.index == b.index
    c = Tokeniseur.depuis_etat(a.etat())
    assert (c.encoder(ENTRAINEMENT, 20) == a.encoder(ENTRAINEMENT, 20)).all()


def test_perturbations_de_mesure() -> None:
    from sous_axe_1_2_classification.robustesse_gru import sans_accents_majuscules, substituer, supprimer_mots, tronquer

    generateur = np.random.default_rng(0)
    texte = "Mémoire de fin d'études présenté par Awa Ngo"
    assert substituer(texte, 0.0, generateur) == texte
    abime = substituer(texte, 1.0, generateur)
    assert len(abime) == len(texte) and abime.count(" ") == texte.count(" ") and abime != texte
    assert supprimer_mots(texte, 0.0, generateur) == texte and supprimer_mots(texte, 1.0, generateur) == ""
    assert tronquer(texte, 0.5) == "Mémoire de fin d'études"
    assert sans_accents_majuscules(texte) == "MEMOIRE DE FIN D'ETUDES PRESENTE PAR AWA NGO"
