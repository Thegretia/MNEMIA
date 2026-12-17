"""Tâche 18 — Comptes et rôles : créer les comptes du personnel, valider les inscriptions en attente,
désactiver ou supprimer un compte, attribuer et retirer les rôles (cumul possible).
Identifiants TC-18-xx = cas de test de docs/cas_de_test_fonctionnels.md.
"""
from .base import ApiTestCase
from . import config as C

NEW_STAFF = {"name": "Nouveau Personnel", "email": "nouveau.personnel@enspd-udo.cm",
             "roles": ["personnel_administratif"]}


def uid(key):
    return C.user(key)["id"]


class DroitsAcces(ApiTestCase):
    ROUTES_LECTURE = ("accounts", "registrations", "audit_log")

    def test_TC_18_01_visiteur_non_connecte_refuse(self):
        for route in self.ROUTES_LECTURE:
            self.assertStatus(self.anon.get(route), 401, route)

    def test_TC_18_02_seul_l_administrateur_a_acces(self):
        for key in ("student", "teacher", "staff"):
            c = self.as_(key)
            for route in self.ROUTES_LECTURE:
                self.assertStatus(c.get(route), 403, f"{key} -> {route}")
        for route in self.ROUTES_LECTURE:
            self.assertStatus(self.as_("admin").get(route), 200, route)

    def test_TC_18_03_actions_d_ecriture_refusees_aux_non_administrateurs(self):
        c = self.as_("staff")
        self.assertStatus(c.post("accounts", NEW_STAFF), 403)
        self.assertStatus(c.post("registration_validate", id=101), 403)
        self.assertStatus(c.post("registration_refuse", id=101), 403)
        self.assertStatus(c.put("account_roles", {"roles": ["administrateur"]}, id=uid("student")), 403)
        self.assertStatus(c.post("account_deactivate", id=uid("student")), 403)
        self.assertStatus(c.delete("account_delete", id=uid("student")), 403)
        self.assertEqual(self.account_by_email(self.as_("admin"), C.user("student")["email"])["roles"], ["etudiant"])

    def test_TC_18_04_escalade_de_privileges_sur_soi_meme_impossible(self):
        c = self.as_("staff")
        self.assertStatus(c.put("account_roles", {"roles": ["administrateur"]}, id=uid("staff")), 403)
        self.assertEqual(c.get("me").data["user"]["roles"], ["personnel_administratif"])


class InscriptionsEnAttente(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.as_("admin")

    def test_TC_18_10_liste_des_inscriptions_avec_statut_de_confirmation(self):
        items = self.admin.get("registrations").data["items"]
        self.assertEqual(len(items), 3)
        by_email = {i["email"]: i for i in items}
        self.assertTrue(by_email["j.abessolo@enspd-udo.cm"]["email_confirmed"])
        self.assertFalse(by_email["b.talla@enspd-udo.cm"]["email_confirmed"])
        self.assertEqual(by_email["c.mvondo@enspd-udo.cm"]["matricule_ou_grade"], "Chargée de cours")

    def test_TC_18_11_valider_un_etudiant_confirme_cree_un_compte_actif_role_etudiant(self):
        r = self.admin.post("registration_validate", id=101)
        self.assertStatus(r, (200, 201))
        acc = self.account_by_email(self.admin, "j.abessolo@enspd-udo.cm")
        self.assertIsNotNone(acc)
        self.assertEqual((acc["roles"], acc["status"]), (["etudiant"], "actif"))
        self.assertEqual(len(self.admin.get("registrations").data["items"]), 2)

    def test_TC_18_12_valider_un_enseignant_donne_le_role_enseignant(self):
        self.assertStatus(self.admin.post("registration_validate", id=102), (200, 201))
        self.assertEqual(self.account_by_email(self.admin, "c.mvondo@enspd-udo.cm")["roles"], ["enseignant"])

    def test_TC_18_13_valider_une_adresse_non_confirmee_est_refuse(self):
        r = self.admin.post("registration_validate", id=103)
        self.assertStatus(r, (409, 422))
        self.assertIsNone(self.account_by_email(self.admin, "b.talla@enspd-udo.cm"))
        self.assertEqual(len(self.admin.get("registrations").data["items"]), 3)

    def test_TC_18_14_double_validation_ne_cree_pas_de_doublon(self):
        self.admin.post("registration_validate", id=101)
        before = len(self.admin.get("accounts").data["items"])
        self.assertStatus(self.admin.post("registration_validate", id=101), (404, 409))
        self.assertEqual(len(self.admin.get("accounts").data["items"]), before)

    def test_TC_18_15_refuser_une_inscription_ne_cree_aucun_compte(self):
        self.assertStatus(self.admin.post("registration_refuse", id=103), 200)
        self.assertIsNone(self.account_by_email(self.admin, "b.talla@enspd-udo.cm"))
        self.assertEqual(len(self.admin.get("registrations").data["items"]), 2)

    def test_TC_18_16_inscription_inexistante(self):
        self.assertStatus(self.admin.post("registration_validate", id=99999), 404)
        self.assertStatus(self.admin.post("registration_refuse", id=99999), 404)

    def test_TC_18_17_la_reponse_de_validation_ne_contient_aucun_secret(self):
        # Le mot de passe est défini par l'utilisateur via le lien reçu par e-mail (hypothèse H8).
        r = self.admin.post("registration_validate", id=101)
        for banned in ("password", "hash", "mot_de_passe"):
            self.assertNotIn(banned, str(r.data).lower())


class CreationComptePersonnel(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.as_("admin")

    def test_TC_18_20_creation_nominale(self):
        r = self.admin.post("accounts", NEW_STAFF)
        self.assertStatus(r, 201)
        acc = self.account_by_email(self.admin, NEW_STAFF["email"])
        self.assertEqual((acc["name"], acc["roles"], acc["status"]), ("Nouveau Personnel", ["personnel_administratif"], "actif"))

    def test_TC_18_21_la_reponse_ne_contient_ni_mot_de_passe_ni_hash(self):
        blob = str(self.admin.post("accounts", NEW_STAFF).data).lower()
        for banned in ("password", "hash", "mot_de_passe"):
            self.assertNotIn(banned, blob)

    def test_TC_18_22_adresse_deja_utilisee_refusee_sans_tenir_compte_de_la_casse(self):
        dup = {**NEW_STAFF, "email": C.user("staff")["email"].upper()}
        self.assertStatus(self.admin.post("accounts", dup), 409)

    def test_TC_18_23_donnees_invalides_refusees(self):
        cases = {
            "email sans arobase": {**NEW_STAFF, "email": "pas-un-email"},
            "email vide": {**NEW_STAFF, "email": ""},
            "nom vide": {**NEW_STAFF, "name": "   "},
            "role inconnu": {**NEW_STAFF, "roles": ["super_admin"]},
            "roles vide": {**NEW_STAFF, "roles": []},
            "roles non liste": {**NEW_STAFF, "roles": "administrateur"},
        }
        for label, payload in cases.items():
            self.assertStatus(self.admin.post("accounts", payload), 400, label)
        self.assertIsNone(self.account_by_email(self.admin, NEW_STAFF["email"]))

    def test_TC_18_24_creation_avec_roles_cumules(self):
        payload = {**NEW_STAFF, "roles": ["personnel_administratif", "enseignant"]}
        self.assertStatus(self.admin.post("accounts", payload), 201)
        acc = self.account_by_email(self.admin, NEW_STAFF["email"])
        self.assertEqual(sorted(acc["roles"]), ["enseignant", "personnel_administratif"])


class AttributionDesRoles(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.as_("admin")

    def set_roles(self, key, roles):
        return self.admin.put("account_roles", {"roles": roles}, id=uid(key))

    def test_TC_18_30_cumul_de_plusieurs_roles(self):
        # Cas de la maquette : Enseignant + Personnel administratif
        r = self.set_roles("teacher", ["enseignant", "personnel_administratif"])
        self.assertStatus(r, 200)
        self.assertEqual(sorted(r.data["account"]["roles"]), ["enseignant", "personnel_administratif"])

    def test_TC_18_31_retrait_d_un_role_conserve_les_autres(self):
        self.set_roles("teacher", ["enseignant", "personnel_administratif"])
        r = self.set_roles("teacher", ["enseignant"])
        self.assertEqual(r.data["account"]["roles"], ["enseignant"])

    def test_TC_18_32_au_moins_un_role_obligatoire(self):
        self.assertStatus(self.set_roles("student", []), 400)
        self.assertEqual(self.account_by_email(self.admin, C.user("student")["email"])["roles"], ["etudiant"])

    def test_TC_18_33_role_inconnu_ou_type_incorrect_refuse(self):
        for bad in (["roi"], "etudiant", None, [1], ["etudiant", "inconnu"]):
            self.assertStatus(self.set_roles("student", bad), 400, repr(bad))

    def test_TC_18_34_doublons_dans_la_liste_ignores(self):
        r = self.set_roles("student", ["etudiant", "etudiant"])
        self.assertStatus(r, 200)
        self.assertEqual(r.data["account"]["roles"], ["etudiant"])

    def test_TC_18_35_operation_idempotente(self):
        self.assertStatus(self.set_roles("student", ["etudiant"]), 200)
        self.assertStatus(self.set_roles("student", ["etudiant"]), 200)

    def test_TC_18_36_compte_inexistant(self):
        self.assertStatus(self.admin.put("account_roles", {"roles": ["etudiant"]}, id=99999), 404)

    def test_TC_18_37_les_roles_modifies_sont_visibles_dans_me_pour_l_utilisateur(self):
        student = self.as_("student")
        self.set_roles("student", ["etudiant", "personnel_administratif"])
        self.assertIn("personnel_administratif", student.get("me").data["user"]["roles"])

    def test_TC_18_38_nouveau_role_effectif_immediatement(self):
        student = self.as_("student")
        self.assertStatus(student.get("stats"), 403)
        self.set_roles("student", ["etudiant", "personnel_administratif"])
        self.assertStatus(student.get("stats"), 200)

    def test_TC_18_39_retrait_du_role_administrateur_effectif_immediatement(self):
        admin2 = self.as_("admin2")
        self.assertStatus(admin2.get("accounts"), 200)
        self.assertStatus(self.set_roles("admin2", ["etudiant"]), 200)
        self.assertStatus(admin2.get("accounts"), 403)   # jeton encore valide mais rôles relus en base

    def test_TC_18_43_un_administrateur_ne_peut_pas_se_retirer_son_propre_role(self):
        self.assertStatus(self.set_roles("admin", ["personnel_administratif"]), (403, 409))
        self.assertIn("administrateur", self.admin.get("me").data["user"]["roles"])

    def test_TC_18_44_il_reste_toujours_au_moins_un_administrateur_actif(self):
        # Un admin peut retirer le rôle d'un AUTRE admin, mais ne peut pas se retirer le sien :
        # l'invariant « au moins un administrateur actif » est donc préservé.
        self.assertStatus(self.set_roles("admin2", ["etudiant"]), 200)
        self.assertStatus(self.set_roles("admin", ["etudiant"]), (403, 409))
        self.assertStatus(self.admin.post("account_deactivate", id=uid("admin")), (403, 409))
        admins = [a for a in self.admin.get("accounts").data["items"]
                  if "administrateur" in a["roles"] and a["status"] == "actif"]
        self.assertGreaterEqual(len(admins), 1)


class DesactivationEtSuppression(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.as_("admin")

    def test_TC_18_50_compte_desactive_ne_peut_plus_se_connecter(self):
        self.assertStatus(self.admin.post("account_deactivate", id=uid("student")), 200)
        self.assertEqual(self.account_by_email(self.admin, C.user("student")["email"])["status"], "desactive")
        self.assertStatus(self.env.new_client().login(C.user("student")["email"]), (401, 403))

    def test_TC_18_51_session_ouverte_coupee_des_la_desactivation(self):
        student = self.as_("student")
        self.assertStatus(student.get("me"), 200)
        self.admin.post("account_deactivate", id=uid("student"))
        self.assertStatus(student.get("me"), (401, 403))

    def test_TC_18_52_compte_desactive_conserve_ses_donnees(self):
        self.admin.post("account_deactivate", id=uid("student"))
        acc = self.account_by_email(self.admin, C.user("student")["email"])
        self.assertEqual((acc["name"], acc["roles"]), ("Ngo Bassa Line", ["etudiant"]))

    def test_TC_18_53_suppression_retire_le_compte_et_bloque_la_connexion(self):
        self.assertStatus(self.admin.delete("account_delete", id=uid("student")), (200, 204))
        self.assertIsNone(self.account_by_email(self.admin, C.user("student")["email"]))
        self.assertStatus(self.env.new_client().login(C.user("student")["email"]), 401)

    def test_TC_18_54_session_ouverte_coupee_apres_suppression(self):
        student = self.as_("student")
        self.admin.delete("account_delete", id=uid("student"))
        self.assertStatus(student.get("me"), (401, 403))

    def test_TC_18_55_suppression_deux_fois(self):
        self.admin.delete("account_delete", id=uid("student"))
        self.assertStatus(self.admin.delete("account_delete", id=uid("student")), 404)

    def test_TC_18_56_un_administrateur_ne_peut_pas_se_desactiver_ni_se_supprimer(self):
        self.assertStatus(self.admin.post("account_deactivate", id=uid("admin")), (403, 409))
        self.assertStatus(self.admin.delete("account_delete", id=uid("admin")), (403, 409))
        self.assertStatus(self.admin.get("me"), 200)

    def test_TC_18_57_comptes_inexistants(self):
        self.assertStatus(self.admin.post("account_deactivate", id=99999), 404)
        self.assertStatus(self.admin.delete("account_delete", id=99999), 404)


class ListeEtRecherche(ApiTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.as_("admin")

    def emails(self, **params):
        return {a["email"] for a in self.admin.get("accounts", params).data["items"]}

    def test_TC_18_60_liste_complete_avec_nom_roles_statut_connexion(self):
        items = self.admin.get("accounts").data["items"]
        self.assertEqual(len(items), 6)
        for a in items:
            for field in ("id", "name", "email", "roles", "status", "last_login"):
                self.assertIn(field, a)

    def test_TC_18_61_aucun_secret_dans_la_liste(self):
        blob = str(self.admin.get("accounts").data).lower()
        for banned in ("password", "hash", "secret", "token"):
            self.assertNotIn(banned, blob)

    def test_TC_18_62_recherche_par_nom_insensible_a_la_casse(self):
        self.assertEqual(self.emails(q="BASSA"), {C.user("student")["email"]})

    def test_TC_18_63_recherche_par_adresse(self):
        self.assertEqual(self.emails(q="kamga.sylvie"), {C.user("staff")["email"]})

    def test_TC_18_64_recherche_sans_resultat(self):
        r = self.admin.get("accounts", {"q": "zzz-introuvable"})
        self.assertStatus(r, 200)
        self.assertEqual(r.data["items"], [])

    def test_TC_18_65_caracteres_speciaux_sans_erreur_serveur(self):
        for q in ("'; DROP TABLE users;--", "%", "_", "<script>alert(1)</script>"):
            self.assertStatus(self.admin.get("accounts", {"q": q}), 200, q)

    def test_TC_18_66_compte_bloque_apres_5_echecs_apparait_bloque_temporairement(self):
        victim = self.env.new_client()
        for _ in range(5):
            victim.login(C.user("student")["email"], "mauvais-mot-de-passe")
        acc = self.account_by_email(self.admin, C.user("student")["email"])
        self.assertEqual(acc["status"], "bloque_temporairement")
        self.assertStatus(self.env.new_client().login(C.user("student")["email"]), (423, 429))

    def test_TC_18_67_statut_desactive_visible(self):
        self.assertEqual(self.account_by_email(self.admin, C.user("disabled")["email"])["status"], "desactive")


class JournalDesActionsSensibles(ApiTestCase):
    """Lien avec la tâche 20 : chaque action sensible laisse une trace (qui, quoi, sur quoi, quand, résultat)."""

    def setUp(self):
        super().setUp()
        self.admin = self.as_("admin")

    def entries(self, action):
        return [e for e in self.admin.get("audit_log").data["items"] if e["action"] == action]

    def check_entry(self, e, target_contains=None, result="succes"):
        for field in ("at", "actor", "action", "target", "result"):
            self.assertIn(field, e)
        self.assertEqual(e["actor"], C.user("admin")["email"])
        self.assertEqual(e["result"], result)
        if target_contains:
            self.assertIn(str(target_contains), e["target"])

    def test_TC_18_70_modification_de_roles_journalisee(self):
        self.admin.put("account_roles", {"roles": ["etudiant", "enseignant"]}, id=uid("student"))
        self.check_entry(self.entries("roles_modifies")[0], uid("student"))

    def test_TC_18_71_desactivation_et_suppression_journalisees(self):
        self.admin.post("account_deactivate", id=uid("student"))
        self.admin.delete("account_delete", id=uid("teacher"))
        self.check_entry(self.entries("compte_desactive")[0], uid("student"))
        self.check_entry(self.entries("compte_supprime")[0], uid("teacher"))

    def test_TC_18_72_creation_et_validation_journalisees(self):
        self.admin.post("accounts", NEW_STAFF)
        self.admin.post("registration_validate", id=101)
        self.assertTrue(self.entries("compte_cree"))
        self.assertTrue(self.entries("inscription_validee"))

    def test_TC_18_73_tentative_refusee_journalisee_en_echec(self):
        self.admin.put("account_roles", {"roles": ["etudiant"]}, id=uid("admin"))   # auto-retrait refusé
        self.check_entry(self.entries("roles_modifies")[0], uid("admin"), result="echec")

    def test_TC_18_74_le_journal_n_est_pas_accessible_aux_autres_roles(self):
        self.assertStatus(self.as_("staff").get("audit_log"), 403)
