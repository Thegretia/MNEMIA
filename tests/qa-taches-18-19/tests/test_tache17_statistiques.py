"""Tâche 17 — Statistiques (Plus) : par année, par filière et par encadrant.
Identifiants TC-17-xx = cas de test de docs/cas_de_test_fonctionnels.md.
Valeurs attendues = jeu fixtures/seed_test_data.json (10 mémoires publiés, 2 à vérifier).
"""
from .base import ApiTestCase
from . import config as C


def as_dict(rows, key):
    return {r[key]: r["count"] for r in rows}


class DroitsAccesStatistiques(ApiTestCase):
    def test_TC_17_01_visiteur_non_connecte_refuse(self):
        self.assertStatus(self.anon.get("stats"), 401)

    def test_TC_17_02_etudiant_refuse(self):
        self.assertStatus(self.as_("student").get("stats"), 403)

    def test_TC_17_03_enseignant_seul_refuse(self):
        self.assertStatus(self.as_("teacher").get("stats"), 403)

    def test_TC_17_04_personnel_administratif_autorise(self):
        self.assertStatus(self.as_("staff").get("stats"), 200)

    def test_TC_17_05_administrateur_autorise(self):
        self.assertStatus(self.as_("admin").get("stats"), 200)

    def test_TC_17_06_compte_desactive_ne_voit_rien(self):
        r = self.env.new_client().login(C.user("disabled")["email"])
        self.assertStatus(r, 403)

    def test_TC_17_07_lecture_seule(self):
        c = self.as_("admin")
        for method in ("post", "put", "delete"):
            r = getattr(c, method)("stats") if method == "delete" else getattr(c, method)("stats", {})
            self.assertStatus(r, (404, 405), f"{method.upper()} sur les statistiques")


class ValeursStatistiques(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.c = self.as_("staff")
        self.s = self.c.get("stats").data

    def test_TC_17_10_indicateurs_globaux(self):
        t = self.s["totals"]
        self.assertEqual((t["published"], t["to_review"], t["filieres"], t["encadrants"]), (10, 2, 3, 4))

    def test_TC_17_11_seuls_les_memoires_publies_sont_comptes(self):
        # 14 mémoires en base : 2 à vérifier, 1 dépublié, 1 archivé ne doivent jamais être comptés
        self.assertEqual(sum(r["count"] for r in self.s["by_year"]), 10)

    def test_TC_17_12_repartition_par_annee(self):
        self.assertEqual(as_dict(self.s["by_year"], "year"), {2022: 1, 2023: 1, 2024: 2, 2025: 4, 2026: 2})

    def test_TC_17_13_annees_en_ordre_croissant(self):
        years = [r["year"] for r in self.s["by_year"]]
        self.assertEqual(years, sorted(years))

    def test_TC_17_14_repartition_par_filiere(self):
        self.assertEqual(as_dict(self.s["by_filiere"], "filiere"),
                         {"SDIA": 5, "Génie Logiciel": 3, "Réseaux et Télécoms": 2})

    def test_TC_17_15_repartition_par_encadrant_memoire_a_deux_encadrants(self):
        # Les mémoires 1 et 5 ont deux encadrants : chacun est compté (hypothèse H2, voir docs)
        self.assertEqual(as_dict(self.s["by_encadrant"], "encadrant"),
                         {"Pr. Mbarga Étienne": 5, "Dr. Ekambi Paul": 3,
                          "Dr. Nkoulou Samuel": 2, "Dr. Ngassa Hélène": 2})

    def test_TC_17_16_encadrants_tries_par_nombre_decroissant(self):
        counts = [r["count"] for r in self.s["by_encadrant"]]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_TC_17_17_coherence_entre_les_trois_vues(self):
        pub = self.s["totals"]["published"]
        self.assertEqual(sum(r["count"] for r in self.s["by_year"]), pub)
        self.assertEqual(sum(r["count"] for r in self.s["by_filiere"]), pub)
        self.assertEqual(self.s["totals"]["filieres"], len(self.s["by_filiere"]))
        self.assertEqual(self.s["totals"]["encadrants"], len(self.s["by_encadrant"]))

    def test_TC_17_18_memoire_sous_embargo_publie_est_compte(self):
        # Hypothèse H1 : un mémoire publié mais sous embargo reste un mémoire publié (id 8, 2026)
        self.assertEqual(as_dict(self.s["by_year"], "year")[2026], 2)

    def test_TC_17_19_aucun_champ_sensible_expose(self):
        blob = str(self.s).lower()
        for banned in ("password", "hash", "token", "@"):
            self.assertNotIn(banned, blob)


class FiltrePeriode(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.c = self.as_("admin")

    def get(self, **params):
        return self.c.get("stats", params)

    def test_TC_17_20_periode_bornes_incluses(self):
        r = self.get(year_from="2024", year_to="2025")
        self.assertStatus(r, 200)
        d = r.data
        self.assertEqual(as_dict(d["by_year"], "year"), {2024: 2, 2025: 4})
        self.assertEqual(d["totals"]["published"], 6)
        self.assertEqual(as_dict(d["by_filiere"], "filiere"), {"SDIA": 3, "Génie Logiciel": 2, "Réseaux et Télécoms": 1})
        self.assertEqual(as_dict(d["by_encadrant"], "encadrant"),
                         {"Pr. Mbarga Étienne": 3, "Dr. Ekambi Paul": 2, "Dr. Nkoulou Samuel": 2, "Dr. Ngassa Hélène": 1})

    def test_TC_17_21_une_seule_annee(self):
        d = self.get(year_from="2025", year_to="2025").data
        self.assertEqual(d["totals"]["published"], 4)
        self.assertEqual(len(d["by_year"]), 1)

    def test_TC_17_22_periode_sans_memoire_renvoie_des_zeros(self):
        r = self.get(year_from="2018", year_to="2019")
        self.assertStatus(r, 200)
        d = r.data
        self.assertEqual(d["totals"]["published"], 0)
        self.assertEqual(d["by_filiere"], [])
        self.assertEqual(d["by_encadrant"], [])
        self.assertEqual(as_dict(d["by_year"], "year"), {2018: 0, 2019: 0})  # hypothèse H3 : années à zéro affichées

    def test_TC_17_23_annees_sans_memoire_dans_la_periode_presentes_a_zero(self):
        d = self.get(year_from="2020", year_to="2023").data
        self.assertEqual(as_dict(d["by_year"], "year"), {2020: 0, 2021: 0, 2022: 1, 2023: 1})

    def test_TC_17_24_periode_inversee_refusee(self):
        self.assertStatus(self.get(year_from="2026", year_to="2020"), 400)

    def test_TC_17_25_valeurs_non_numeriques_refusees(self):
        for bad in ("abcd", "20x4", "-2024", "2024.5", "", "99999"):
            self.assertStatus(self.get(year_from=bad), 400, f"year_from={bad!r}")

    def test_TC_17_26_tentative_injection_sql_ne_provoque_pas_d_erreur_serveur(self):
        for bad in ("2024; DROP TABLE memoires;--", "2024' OR '1'='1", "1 UNION SELECT password FROM users"):
            r = self.get(year_to=bad)
            self.assertStatus(r, 400, f"year_to={bad!r}")

    def test_TC_17_27_indicateur_a_verifier_independant_de_la_periode(self):
        # Hypothèse H4 : la file « à vérifier » est un état courant, pas une statistique de période
        self.assertEqual(self.get(year_from="2022", year_to="2022").data["totals"]["to_review"], 2)


class NonRegressionAvecAutresTaches(ApiTestCase):
    def test_TC_17_30_publier_une_fiche_met_a_jour_les_statistiques(self):
        c = self.as_("staff")
        before = c.get("stats").data["totals"]
        self.assertStatus(c.post("publish_memoire", id=9), 200)   # mémoire 9 : 2025, SDIA, Dr. Ngassa
        d = c.get("stats").data
        self.assertEqual(d["totals"]["published"], before["published"] + 1)
        self.assertEqual(d["totals"]["to_review"], before["to_review"] - 1)
        self.assertEqual(as_dict(d["by_year"], "year")[2025], 5)
        self.assertEqual(as_dict(d["by_filiere"], "filiere")["SDIA"], 6)
        self.assertEqual(as_dict(d["by_encadrant"], "encadrant")["Dr. Ngassa Hélène"], 3)

    def test_TC_17_31_retrait_du_role_personnel_ferme_l_acces_immediatement(self):
        admin, staff = self.as_("admin"), self.as_("staff")
        self.assertStatus(staff.get("stats"), 200)
        staff_id = C.user("staff")["id"]
        self.assertStatus(admin.put("account_roles", {"roles": ["etudiant"]}, id=staff_id), 200)
        self.assertStatus(staff.get("stats"), 403)
