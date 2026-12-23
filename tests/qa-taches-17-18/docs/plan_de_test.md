# Plan de test — tâches 17 (Statistiques) et 18 (Comptes et rôles)

**Projet** : Plateforme intelligente d'archivage, de recherche et d'exploration des mémoires — Master 1 SDIA, ENSPD / Université de Douala
**Sous-axe** : 3.4 — Vérification et fiabilisation de la solution (Tests & assurance qualité), axe 3 Frontend, intégration & qualité
**Rédacteur** : KENTO ZEUFACK Lynus Parfait
**Version** : 1.0 — 15 décembre 2026

## 1. Objet et périmètre

La mission du sous-axe 3.4 est de préparer et exécuter les tests unitaires, d'intégration et fonctionnels, de vérifier les droits, les performances et les parcours prioritaires, et de suivre les anomalies et les tests de non-régression avant validation. Ce plan l'applique à deux fonctionnalités de la liste des interfaces :

| Tâche | Fonctionnalité | Rôles concernés | Priorité |
|---|---|---|---|
| 17 | Statistiques (Plus) : mémoires publiés par année, par filière et par encadrant | Personnel administratif, administrateur | Moyenne (fonction « Plus ») |
| 18 | Comptes et rôles : créer les comptes du personnel, valider les inscriptions en attente, désactiver ou supprimer un compte, attribuer et retirer les rôles (cumul possible) | Administrateur | Haute |

Sources : PDF « Interfaces et fonctionnalités associées », maquettes 17 et 18 (`docs/maquettes/ecran_17_statistiques.png` et `docs/maquettes/ecran_18_comptes_roles.png`), charte graphique MNEMIA (police Manrope), liste de répartition des équipes.

**Hors périmètre** : connexion, inscription et réinitialisation (tâches 1 à 4), catalogue, import, revue de fiche (tâches 6 à 16), listes de référence, journal, sauvegardes (tâches 19 à 21). Ils ne sont touchés que lorsqu'ils interagissent avec 17 et 18 (journalisation, publication d'une fiche, statut « bloqué », rôles et menus).

## 2. Stratégie par niveau de test

| Niveau | Ce qui est fait ici | Où |
|---|---|---|
| Unitaire | Non livré : les tests unitaires du calcul des statistiques et des règles de rôles appartiennent au code backend (sous-axe 2.1 / 2.2) et frontend (3.1). Les cas `TC-17-10` à `TC-17-27` et `TC-18-30` à `TC-18-44` donnent les valeurs et règles à reprendre. | Dépôts backend et frontend |
| Intégration / API | 81 tests automatisés `unittest` sur le contrat HTTP : droits, exactitude des chiffres, règles métier, sécurité de session, journalisation. | `tests/` |
| Fonctionnel interface | 35 cas manuels écran par écran, rattachés aux maquettes. | `docs/cas_de_test_fonctionnels.md` |
| Droits | Matrice rôle × action vérifiée dans chaque classe `DroitsAcces*`. | `tests/` |
| Performance | Mesure du p95 sur 30 appels (seuil 500 ms, réglable). | `tests/test_performance_securite.py` |
| Non-régression | Suite complète rejouée à chaque *push* (GitHub Actions) ; cas inter-tâches `TC-17-30`, `-31`, `TC-18-37` à `-39`. | `.github/workflows/tests.yml` |

## 3. Environnement et données

- **Backend visé** : Flask, authentification JWT en cookie sécurisé, PostgreSQL (axe 2). Les routes sont centralisées dans `tests/config.py` (dictionnaire `ROUTES`) ; si les routes réelles diffèrent de celles supposées, seul ce dictionnaire change.
- **Données** : `fixtures/seed_test_data.json` à charger dans une **base de test jamais partagée avec la démonstration**. Chaque test suppose cet état initial ; pour viser le vrai backend, fournir un point d'entrée de remise à zéro (`API_RESET_URL`) ou relancer la base entre deux tests.
- **API de référence** : `reference_api/app.py` implémente le contrat attendu. Elle a servi à valider les tests eux-mêmes et sert de spécification exécutable ; elle n'est pas le backend du projet.
- **Navigateurs** : dernière version de Chrome et Firefox, plus une exécution en PWA installée sur téléphone pour les cas `UI-17-11` et `UI-18-21`.

## 4. Critères d'entrée, de sortie et de blocage

- **Entrée** : routes des tâches 17 et 18 déployées en environnement de test ; jeu de données chargé ; maquettes figées.
- **Sortie (validation de la tâche)** : 100 % des tests de priorité Haute réussis ; aucune anomalie de gravité Haute ouverte ; anomalies Moyennes documentées avec contournement ; cas d'interface exécutés et tracés dans `suivi_tests_et_anomalies.xlsx`.
- **Blocage** : toute faille de contrôle d'accès (un rôle non autorisé accède à une donnée ou à une action) ou fuite de secret (mot de passe, hash, jeton) arrête la validation.

## 5. Risques principaux et réponse

| Risque | Gravité | Réponse |
|---|---|---|
| Un jeton JWT reste valable après retrait de rôle ou désactivation | Haute | `TC-17-31`, `TC-18-38`, `-39`, `-51`, `-54` ; question de conception Q-08 |
| Un administrateur se verrouille hors de la plateforme | Haute | `TC-18-43`, `-44`, `-56` ; Q-07 |
| Escalade de privilèges (un non-administrateur s'attribue un rôle) | Haute | `TC-18-03`, `-04` |
| Statistiques fausses (comptage des fiches non publiées, doublons d'encadrants) | Haute | `TC-17-10` à `-18` ; Q-03 |
| Suppression d'un compte liée à des mémoires et à un historique | Haute | Q-05 (règle à définir) |
| Interface divergente de la maquette | Basse | cas `UI-xx-13`, `UI-18-22` |

## 6. Hypothèses et points à confirmer

Les spécifications laissent huit points ouverts (H1 à H8) et dix questions (Q-01 à Q-10), listés dans `docs/registre_anomalies_et_questions.md`. Les tests concernés sont écrits avec l'hypothèse la plus probable ; si l'équipe tranche autrement, la valeur attendue est à modifier à un seul endroit du test.

## 7. Planning proposé

1. Valider les hypothèses H1 à H8 avec les sous-axes 2.1 (backend) et 3.1 (interface) et le pilotage.
2. Brancher la suite sur le backend de test, corriger les routes dans `ROUTES`, enregistrer les anomalies.
3. Dérouler les cas d'interface dès que les écrans sont disponibles.
4. Rejouer toute la suite avant chaque livraison ; mettre à jour le tableau de suivi.

## 8. Livrables

`docs/` (ce plan, cas de test, matrice de traçabilité, registre des anomalies, rapport d'exécution), `tests/`, `fixtures/`, `reference_api/`, `suivi_tests_et_anomalies.xlsx`, `.github/workflows/tests.yml`.
