# Rapport de mesures — recherche (sous-axe 2.4)

Date : 16/12/2026 · code : branche `axell-recherche-contextualisee` · vocabulaire `2026-12-16.1`.

## Temps de réponse (objectif O4 : < 3 s, percentile retenu p95 — décision D10 à valider)

Commande, sur une base PostgreSQL locale jetable (le script la vide) : `BENCHMARK_DATABASE_URL=… MNEMIA_BENCHMARK_CONFIRM=WIPE python scripts/measure_search.py`.
Configuration : Linux, **1 CPU** partagée entre PostgreSQL 16.16, Python et le générateur de charge ; **1 000 mémoires fictives** (aléatoires, seed 42) ; sans PDF ; durée mesurée côté serveur (service + chargement des relations), hors réseau HTTP ; une requête de chauffe avant mesure (cache chaud).

| Requête | Mode | p50 ms | p95 ms | max ms |
|---|---|---:|---:|---:|
| phrase libre | séquentiel (20) | 10,7 | 15,5 | 20,2 |
| phrase libre | 50 simultanés (200) | 400,1 | 798,7 | 949,0 |
| mot seul | séquentiel | 13,0 | 16,4 | 16,8 |
| mot seul | 50 simultanés | 456,3 | 900,3 | 1274,3 |
| encadrant + année | séquentiel | 8,1 | 10,8 | 53,5 |
| encadrant + année | 50 simultanés | 286,8 | 564,8 | 627,9 |
| critères seuls | séquentiel | 6,1 | 6,5 | 8,3 |
| critères seuls | 50 simultanés | 283,1 | 455,9 | 592,2 |
| faute de frappe | séquentiel | 10,7 | 15,1 | 16,7 |
| faute de frappe | 50 simultanés | 321,7 | 550,1 | 767,2 |

Pire p95 : 900 ms < 3 000 ms. **Limites** : données aléatoires (pas de vraie distribution de mots), cache chaud, pas de couche HTTP/TLS, 50 « utilisateurs » = 50 threads exécutant en boucle (charge plus dure qu'un usage réel).

## Non mesuré

Précision, rappel, MRR : le jeu de requêtes avec jugements de pertinence et les seuils (D11) ne sont pas fixés ; aucune valeur n'est avancée. Comparaison à une recherche simple : non réalisée. Tolérance aux fautes (R3) : **non fournie** (« detectoin » ne trouve rien) — limite documentée ; `pg_trgm` ou un moteur dédié à n'ajouter que si une mesure le justifie.
