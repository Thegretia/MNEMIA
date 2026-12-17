# Architecture — recherche lexicale (sous-axe 2.4)

Décision de la fiche : **PostgreSQL seul** (option 1). Pas de moteur dédié tant qu'une mesure ne le justifie pas.

```
GET /memoires ─► api/routers/memories.py          (court : HTTP, audit des refus)
                   └► services/search/service.py   orchestration
                        ├ params.py      validation (chaînes brutes → filtres typés)
                        ├ preprocess.py  q → mots-clés pondérés + critères   (fonction pure)
                        ├ visibility.py  droits → condition SQL              (source unique)
                        └ query.py       WHERE + score ts_rank_cd + pagination
```

- **Normalisation** : `backend/domain/text.py` (minuscules, accents, apostrophes, élisions). Vocabulaire versionné dans `backend/domain/search_vocabulary.py`.
- **Index** : migration `0002_memory_search` — configuration `mnemia_fr` (`french` + `unaccent`), colonne générée `memories.search_vector` (thème poids A, résumé poids B), index GIN. Absente de l'ORM : `alembic/env.py` la masque à `alembic check`.
- **Droits** : personnel = tout ; sinon publié ET (accès normal OU embargo strictement passé, jour de Douala). Jamais appliqués après la pagination.
- **Score** : Σ poids × `ts_rank_cd` + 0,5 × poids si un nom de participant correspond (mot ≥ 3 caractères). Un seul calcul lexical par champ.
- **Requêtes SQL par recherche** : constantes (indépendantes du nombre de résultats).
