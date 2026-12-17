# Suivi — sous-axe 2.4, recherche lexicale contextualisée

Branche de travail : `axell-recherche-contextualisee`.
Une phase n'est close que si **tous** ses critères de sortie sont observés. Un test ignoré (`skipped`) n'est pas un test réussi.

## Environnement de validation

| Élément | Valeur |
|---|---|
| Python | 3.12.3 |
| PostgreSQL | 16.16 (Ubuntu), `unaccent` et `vector` installés ; instance jetable, port 5433 |
| Bases | `mnemia_dev` (migrations manuelles), `mnemia_test` (suite de tests, remise à zéro par la fixture) |
| Commande tests (sans PG) | `PYTHONPATH=. pytest backend/tests -q` |
| Commande tests (avec PG) | `TEST_DATABASE_URL=postgresql+psycopg://mnemia:mnemia@127.0.0.1:5433/mnemia_test PYTHONPATH=. pytest backend/tests -q` |

## Journal des phases

| Phase | État | Preuves |
|---|---|---|
| P0 Audit et environnement | **Close** | 7 tests d'origine verts ; `alembic upgrade head` OK sur PostgreSQL 16 ; une seule tête (`0001_initial`) ; `alembic check` : « No new upgrade operations detected » |
| P1 Analyse et décisions | **Close** | Décisions D1–D12 écrites dans `docs/journal.md` avec leur statut ; questions ⚠ à poser à l'utilisateur dans le compte rendu |
| P2 Données et règles | **Close** | Migration `0002_memory_search` : upgrade → check → downgrade → upgrade OK sur PG 16 ; une seule tête ; colonne recalculée ; GIN utilisable ; SQLite inchangé ; `normalize_text` testée ; 36 passed / 0 skipped avec PG, 29 passed / 7 skipped sans |
| P3 Prétraitement | **Close** | `prepare_query` pure ; 32 tests unitaires (phrase UNESCO, année+filière, accents, encadrant, bornes d'année, vide, 201 caractères, entrées hostiles, plafond de 12 mots-clés) |
| P4 Recherche PostgreSQL et droits | **Close** | `visibility.py` écrit et testé **avant** le score (11 cas) ; service : 23 cas (accents, thème > résumé, noms, R4 à 100 %, 25 ex æquo sans doublon, plusieurs participants = 1 ligne, requêtes SQL constantes 1 vs 20 résultats, validation) ; droits de bout en bout : 24 cas (R5, R6, R7, T07) |
| P6 API | **Close** | `GET /api/v1/memoires` et `/references` ; 19 tests d'API (forme JSON exacte, 401/403/422, audit sans la saisie, counts réservés au personnel, T04→T07 de bout en bout) ; OpenAPI des routes existantes **identique** au commit de base |
| P7 Mesures | **Close (partielle)** | `docs/rapport-mesures-recherche.md` : p95 max 900 ms à 50 clients. Précision/rappel **non mesurés** (seuils D11 non fixés) |
| P8 Documentation | **Close** | `docs/api.md`, `architecture.md`, `contrat-donnees.md`, `journal.md`, rapport de mesures |

## Résultat final

145 tests passent avec PostgreSQL (0 ignoré) ; 63 passent et 82 sont ignorés sans PostgreSQL (ces 82 ne valident rien).
