# QA — Tâches 17 (Statistiques) et 18 (Comptes et rôles)

Plateforme intelligente d'archivage des mémoires — Master 1 SDIA, ENSPD / Université de Douala
Sous-axe 3.4 « Tests & assurance qualité » — KENTO ZEUFACK Lynus Parfait

## Contenu

| Élément | Rôle |
|---|---|
| `docs/plan_de_test.md` | Plan de test : périmètre, stratégie, critères d'entrée et de sortie, risques |
| `docs/cas_de_test_fonctionnels.md` | 35 cas d'interface manuels + catalogue des 81 tests automatisés |
| `docs/matrice_tracabilite.md` | Exigences du PDF et des maquettes → cas de test |
| `docs/registre_anomalies_et_questions.md` | 2 écarts de maquette, 10 questions de spécification, 8 hypothèses |
| `docs/rapport_execution.md` | Résultats réels, test par mutation, limites |
| `docs/journal_execution_api_reference.txt` | Sortie brute de l'exécution des 81 tests |
| `suivi_tests_et_anomalies.xlsx` | Tableau de suivi (tests, anomalies, traçabilité, synthèse) |
| `tests/` | 81 tests automatisés (`unittest`, bibliothèque standard) |
| `fixtures/seed_test_data.json` | Jeu de données de test partagé |
| `reference_api/app.py` | API de référence du contrat (pas le vrai backend) |
| `.github/workflows/tests.yml` | Exécution automatique à chaque push |

## Lancer les tests

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -t . -v
```

Par défaut, les tests visent l'API de référence : ils passent tous (81/81).

## Les lancer contre le vrai backend

```bash
export API_BASE_URL=http://localhost:5000      # backend de TEST, base chargée avec fixtures/seed_test_data.json
export API_RESET_URL=http://localhost:5000/api/test/reset   # optionnel : remet la base à l'état initial avant chaque test
python -m unittest discover -s tests -t . -v
```

- Si les routes diffèrent, modifier uniquement `ROUTES` dans `tests/config.py`.
- Variables facultatives : `PERF_P95_MS` (seuil, 500 par défaut), `PERF_RUNS`, `EXPECT_SECURE_COOKIE=0` (si le test tourne en HTTP), `AUTH_COOKIE_NAME`.
- Ne jamais viser une base de production : les tests créent, modifient et suppriment des comptes.

## Note pour GitHub

Si ce dossier est la racine du dépôt, le workflow GitHub Actions fonctionne tel quel. S'il est placé dans un sous-dossier du dépôt de l'équipe, déplacer `.github/workflows/tests.yml` à la racine du dépôt et préfixer les commandes par le nom du dossier.
