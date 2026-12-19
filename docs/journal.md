# Journal des décisions

Chaque décision porte un statut : **validée** (confirmée par le responsable) ou **à valider**.
Les lignes ⚠ touchent aux droits d'accès : le défaut le plus restrictif est appliqué en attendant.

## Sous-axe 2.4 — recherche lexicale contextualisée

### Décisions de départ (16/12/2026)

| # | Décision | Statut |
|---|---|---|
| D1 ⚠ | Fiche confidentielle ou sous embargo, pour un non-personnel : **invisible** (ni titre, ni compteur) | à valider |
| D2 ⚠ | Auteur ou encadrant d'une fiche : **aucun droit supplémentaire** (le modèle n'a pas de « droit explicite ») | à valider |
| D3 ⚠ | Jour de `embargo_until` : encore sous embargo ; visible le lendemain (fuseau Africa/Douala) | à valider |
| D4 ⚠ | Personnel administratif (`admin_staff` et héritiers) : voit tous les statuts et niveaux | à valider |
| D5 | Texte intégral : non. On cherche dans les fiches (thème, résumé, personnes, filière, année) | à valider |
| D6 | Filtres : année, filière, auteur, encadrant, thème | à valider |
| D7 | Accents et casse ignorés (scénario R2) | à valider |
| D8 | Tri : pertinence, puis année décroissante, puis `id` | à valider |
| D9 | Pagination : 20 par défaut, 100 au maximum | à valider |
| D10 | Percentile de la cible de 3 s : p95 | à valider |
| D11 | Seuils de précision et de rappel : non fixés ; le groupe les fixe **avant** les mesures | ouverte |
| D12 | Un seul backend (FastAPI de la branche de référence), cookie JWT, préfixe `/api/v1`, noms de champs du contrat Import/Gestion | à valider |

### Compléments de vocabulaire (phase P2, à valider)

La spécification fixe des listes ; ces ajouts en sont des déclinaisons minimes, isolées dans
`backend/domain/search_vocabulary.py` (version `VOCABULARY_VERSION`) :

- Pluriels des mots faibles (`etudes`, `rapports`, `analyses`, `systemes`).
- Bruit : `travail`, `travaux`. Sans cela, « travaux encadrés par Ngassa en 2024 » exigerait que le mot « travaux » figure dans la fiche.
- Déclencheurs : formes accordées (`encadrés par`, `encadrées par`, `dirigés par`…), pluriel d'`encadreur`, et `encadrant(s)`, `auteur(s)`, car `encadrant` et `auteur` sont les noms des filtres de l'API.
- Titres ignorés à l'intérieur d'un nom capturé : `dr`, `pr`, `prof`, `professeur`, `docteur`, `m`, `mr`, `mme`, `mlle`, `monsieur`, `madame`. L'encadrante citée par le dossier est « Dr. Noulapeu Ngaffo Armielle ».
- La liste de mots « forts » reste **vide** : aucun jeu de test ne justifie de valeur.

### Risques connus

- **Élision et noms à apostrophe.** `normalize_text("N'Gassa")` donne `gassa` (l'élision `n'` est supprimée comme le prescrit la spécification). C'est cohérent des deux côtés tant que l'import écrit `people.normalized_name` avec la même fonction ; sinon le nom n'est pas retrouvé.
- **Contrat d'import.** `people.normalized_name` est écrit par `backend.db.repositories.get_or_create_person`, avec `normalize_text`. L'import doit passer par cette fonction.
- **Termes courts.** La configuration française ignore certains termes (`C++` ne produit aucun lexème). Limite documentée, non contournée sans test.
- **Colonne `search_vector`** : créée par la migration `0002_memory_search`, absente de l'ORM et de `backend/db/schema.sql` (généré depuis l'ORM). Ne pas régénérer `schema.sql` pour ce changement.

## Sous-axe 2.2 — persistance du catalogue (17/12/2026)

| # | Décision | Statut |
|---|---|---|
| P1 | `memories.theme` accepte `NULL` (migration `0003_catalog_missing_fields`) : sans cela, un import au thème illisible ne pouvait pas être enregistré sans inventer une valeur (RG06) | à valider |
| P2 | Une fiche publiée a toujours un thème : contrôle à l'approbation et contrainte en base | à valider |
| P3 | Une seule normalisation des noms, celle de la recherche. « Jean-Paul » était enregistré `jean-paul` mais recherché `jean paul`. La migration corrige les noms existants | à valider |
| P4 | Deux homonymes parfaits partagent la même personne : le nom est la seule information lue sur la page de garde | à valider |

## Stockage privé des PDF (19/12/2026)

Périmètre : stockage privé, consultation sécurisée, remplacement et gestion des références ; tout accès à un fichier vérifie les autorisations. Détail des routes : `docs/api.md`.

| # | Décision | Statut |
|---|---|---|
| S1 | Fichiers sur disque privé (`STORAGE_ROOT`) sous clé opaque ; la base garde clé, taille et SHA-256 (§6.2) | à valider |
| S2 | La lecture du PDF réutilise `memory_access.check_access` : une seule règle pour recherche, PDF et chatbot | à valider |
| S3 ⚠ | Fiche non publiée : `404` pour un non-personnel (existence non révélée) ; confidentiel ou embargo : `403` avec message | à valider |
| S4 ⚠ | Non-personnel : seul un PDF `ready` est servi, comme `pdf_url` de la recherche | à valider |
| S5 | Un remplacement ne supprime jamais l'ancien fichier (§9.6) ; restauration réservée à `administrator` (RG07) | à valider |
| S6 | Intégrité (taille + SHA-256) vérifiée avant chaque diffusion, avec cache tant que le fichier n'a pas changé | à valider |
| S7 | Migration `0004_document_versions` : colonnes `version` et `replaces_id` sur `document_sources` | à valider |
| S8 | Relecture CodeRabbit (PR #74) : limite du corps HTTP avant l'analyse multipart, lecture du personnel journalisée, restauration vérifiée, verrouillée et sans réécriture de l'historique, fichiers conservés si l'issue du commit est inconnue | à valider |

### Point à arbitrer

- ⚠ **Dernier jour d'embargo.** D3 indique « jour de `embargo_until` : encore sous embargo », et la recherche l'applique (`search/visibility.py`, `recherche_page.py` : `embargo_until < today`). En revanche `check_access` et `visible_filter` (`services/memory_access.py` : `embargo_until <= today`) ouvrent l'accès dès ce jour-là. Le PDF applique la borne D3 en plus de `check_access` (`embargo_still_active`). Il reste à aligner `memory_access.py` sur D3 avec son auteur.

### Mesure

`pytest backend/tests` sous SQLite : 153 réussis (dont 17 du stockage), 84 ignorés (tests PostgreSQL, sans `TEST_DATABASE_URL`).
