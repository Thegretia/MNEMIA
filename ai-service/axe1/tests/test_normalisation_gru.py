"""Tests de nettoyage GRU. Exemples synthétiques fabriqués à la main
(aucune donnée réelle). À relancer sur les vraies transcriptions du train
dès qu'elles sont disponibles."""

import unittest

from sous_axe_1_2_classification.normalisation_gru import (
    MOTS_PROTEGES,
    nettoyer_texte_gru,
    rapport_mots_frequents,
)


class TestNettoyage(unittest.TestCase):
    def test_vide_et_none(self):
        self.assertEqual(nettoyer_texte_gru(None), "")
        self.assertEqual(nettoyer_texte_gru(""), "")
        self.assertEqual(nettoyer_texte_gru("   \n\t "), "")

    def test_espaces_et_sauts_de_ligne(self):
        self.assertEqual(
            nettoyer_texte_gru("  Mémoire   de \n\n Master  "), "mémoire de master"
        )

    def test_espace_insecable(self):
        self.assertEqual(nettoyer_texte_gru("a\u00a0b"), "a b")

    def test_ligatures(self):
        self.assertEqual(nettoyer_texte_gru("\ufb01nal \ufb02ux"), "final flux")

    def test_oe_conserve(self):
        self.assertEqual(nettoyer_texte_gru("Cœur"), "cœur")

    def test_apostrophes(self):
        self.assertEqual(nettoyer_texte_gru("l\u2019université"), "l'université")

    def test_accents_composes_en_nfc(self):
        self.assertEqual(nettoyer_texte_gru("e\u0301te\u0301"), "été")

    def test_caracteres_invisibles_et_controle(self):
        self.assertEqual(nettoyer_texte_gru("ab\u200bc"), "abc")
        self.assertEqual(nettoyer_texte_gru("soft\u00adhyphen"), "softhyphen")
        self.assertEqual(nettoyer_texte_gru("a\x00b"), "a b")

    def test_chiffres_et_ponctuation_conserves(self):
        self.assertEqual(nettoyer_texte_gru("Année 2026."), "année 2026.")

    def test_pas_de_correction_ocr(self):
        # « 2O26 » (lettre O) reste tel quel : la correction est le rôle du
        # normaliseur de métadonnées (J4), pas du nettoyage GRU.
        self.assertEqual(nettoyer_texte_gru("2O26"), "2o26")

    def test_mots_proteges_conserves(self):
        texte = " ".join(m.capitalize() for m in MOTS_PROTEGES)
        resultat = nettoyer_texte_gru(texte).split()
        for mot in MOTS_PROTEGES:
            self.assertIn(mot, resultat)

    def test_idempotence(self):
        brut = "  \ufb01nal   l\u2019É\u0301tat \n 2O26  "
        une_fois = nettoyer_texte_gru(brut)
        self.assertEqual(nettoyer_texte_gru(une_fois), une_fois)

    def test_rapport_mots_frequents(self):
        corpus = [
            {"doc_id": "d1", "texte": "Mémoire de Master mémoire", "label": "memoire"},
            {"doc_id": "d2", "texte": "Facture client", "label": "autre"},
        ]
        rapport = rapport_mots_frequents(corpus, top=5)
        self.assertEqual(rapport["memoire"]["mots_perdus"], [])
        self.assertEqual(rapport["autre"]["mots_perdus"], [])


if __name__ == "__main__":
    unittest.main()
