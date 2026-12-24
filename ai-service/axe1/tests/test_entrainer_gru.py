"""Branche texte GRU : séquences, sauvegarde et rechargement à l'identique (tâche J2 de KPOUMIE)."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from sous_axe_1_2_classification.entrainer_gru import statistiques_sequences
from sous_axe_1_2_classification.modeles import ModeleGRU
from sous_axe_1_2_classification.persistance import ErreurEmpreinte, charger, sauvegarder

PARAMETRES = {
    "taille_vocabulaire": 100,
    "dimension_plongement": 8,
    "dimension_cachee": 8,
    "longueur_sequence": 6,
    "epoques_gru": 2,
    "lot": 4,
    "taux_apprentissage_gru": 0.01,
}
TEXTES = ["mémoire de fin d'études présenté par", "rapport de stage en entreprise"] * 4
Y = np.array([1, 0] * 4)
IMAGES = np.zeros((len(TEXTES), 1))


def _modele() -> ModeleGRU:
    modele = ModeleGRU(PARAMETRES, graine=11)
    modele.entrainer(IMAGES, TEXTES, Y)
    return modele


def test_statistiques_des_sequences() -> None:
    stats = statistiques_sequences(_modele(), [*TEXTES, "", "mot inconnu absent"], longueur=6)
    assert stats["textes_vides"] == 1
    assert stats["vocabulaire"] >= 2 and 0 < stats["part_sequences_tronquees"] < 1
    assert 0 < stats["part_jetons_inconnus"] < 1


def test_sauvegarde_et_rechargement_identiques(tmp_path: Path) -> None:
    modele = _modele()
    empreintes = sauvegarder(modele, tmp_path)
    assert set(empreintes) == {"gru.pt", "gru_tokeniseur.json"}
    recharge = charger("gru", PARAMETRES, tmp_path, empreintes)
    assert np.array_equal(recharge.predire(IMAGES, TEXTES), modele.predire(IMAGES, TEXTES))


def test_fichier_modifie_refuse(tmp_path: Path) -> None:
    empreintes = sauvegarder(_modele(), tmp_path)
    (tmp_path / "gru_tokeniseur.json").write_text("{}", encoding="utf-8")
    try:
        charger("gru", PARAMETRES, tmp_path, empreintes)
    except ErreurEmpreinte:
        return
    raise AssertionError("un tokenizer modifié doit être refusé")


def test_registre_sans_empreinte_du_tokeniseur_refuse(tmp_path: Path) -> None:
    empreintes = sauvegarder(_modele(), tmp_path)
    del empreintes["gru_tokeniseur.json"]
    try:
        charger("gru", PARAMETRES, tmp_path, empreintes)
    except ErreurEmpreinte as erreur:
        assert "gru_tokeniseur.json" in str(erreur)
        return
    raise AssertionError("un fichier chargé sans empreinte doit être refusé")


def test_registre_vide_refuse(tmp_path: Path) -> None:
    sauvegarder(_modele(), tmp_path)
    try:
        charger("gru", PARAMETRES, tmp_path, {})
    except ErreurEmpreinte:
        return
    raise AssertionError("un registre vide doit être refusé")
