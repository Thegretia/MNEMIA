"""Tests de la correspondance zones/champs (exemples synthétiques)."""

import unittest
from pathlib import Path

from sous_axe_1_3_detection.correspondance_zones_champs import (
    ZONE_VERS_CHAMP,
    appliquer_correspondance,
    champ_pour_zone,
    champs_vides,
    lire_noms_yaml,
    verifier_noms_classes,
)

RACINE = Path(__file__).resolve().parents[1]


class TestCorrespondance(unittest.TestCase):
    def test_les_quatre_zones(self):
        self.assertEqual(champ_pour_zone("THEME"), "theme")
        self.assertEqual(champ_pour_zone("AUTEURS"), "auteurs")
        self.assertEqual(champ_pour_zone("ENCADRANTS"), "encadrants")
        self.assertEqual(champ_pour_zone("ANNEE"), "annee")

    def test_casse_et_espaces_toleres(self):
        self.assertEqual(champ_pour_zone("  theme "), "theme")

    def test_zone_inconnue_refusee(self):
        with self.assertRaises(ValueError):
            champ_pour_zone("RESUME")

    def test_champs_vides(self):
        self.assertEqual(
            champs_vides(),
            {"theme": "", "auteurs": [], "encadrants": [], "annee": "", "resume": ""},
        )

    def test_champs_vides_independants(self):
        a, b = champs_vides(), champs_vides()
        a["auteurs"].append("X")
        self.assertEqual(b["auteurs"], [])

    def test_zones_absentes_restent_vides(self):
        champs = appliquer_correspondance({"THEME": "Reconnaissance de sons"})
        self.assertEqual(champs["theme"], "Reconnaissance de sons")
        self.assertEqual(champs["auteurs"], [])
        self.assertEqual(champs["encadrants"], [])
        self.assertEqual(champs["annee"], "")
        self.assertEqual(champs["resume"], "")

    def test_texte_brut_non_modifie(self):
        brut = "2O26"
        self.assertEqual(appliquer_correspondance({"ANNEE": brut})["annee"], brut)

    def test_resume_n_a_pas_de_zone(self):
        self.assertNotIn("resume", {i["champ"] for i in ZONE_VERS_CHAMP.values()})

    def test_verifier_noms_classes_ok(self):
        rapport = verifier_noms_classes(["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"])
        self.assertTrue(rapport["ok"])

    def test_verifier_noms_classes_ecarts(self):
        rapport = verifier_noms_classes(["THEME", "AUTEUR", "ENCADRANTS", "ANNEE"])
        self.assertFalse(rapport["ok"])
        self.assertEqual(rapport["manquantes"], ["AUTEURS"])
        self.assertEqual(rapport["inconnues"], ["AUTEUR"])

    def test_alias_titre_de_la_chaine_yolo(self):
        self.assertEqual(champ_pour_zone("titre"), "theme")

    def test_noms_des_fichiers_de_classes_du_depot(self):
        for chemin in (
            "sous_axe_1_3_detection/format_yolo/config/classes.yaml",
            "sous_axe_1_3_detection/yolo/data.yaml",
            "sous_axe_1_1_corpus/annotation/config/data.yaml",
        ):
            with self.subTest(chemin=chemin):
                self.assertTrue(verifier_noms_classes(lire_noms_yaml(RACINE / chemin))["ok"])


if __name__ == "__main__":
    unittest.main()
