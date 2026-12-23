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

## 2026-12-21 : intégration du frontend (axe 3) et du backend (axe 2)

- Le backend officiel est celui de l'axe 2 (`backend/api`, préfixe `/api/v1`, session par cookie et jeton CSRF). Le premier backend de démonstration (`backend/app`, `/api/auth`) est retiré : plus aucun écran ne l'appelait. Il reste dans l'historique Git (commit 50a1877).
- Les appels du frontend passent tous par `frontend/src/api` et `frontend/src/services`, qui traduisent les noms du backend (`authors`, `year`…) vers ceux des écrans.
- Encore sans route backend : sauvegardes et restauration (tâche 21), image de la page de garde et zones lues pendant la revue.

## 2026-12-15 : fusion du travail de Teuda (tâches 1 et 2) dans main

- Backend FastAPI de Teuda placé dans `backend/app` (tests : `backend/tests`, 7 tests verts). Les dossiers `api/`, `db/`, `domain/`, `services/` de main restent vides, en attente d'une décision d'équipe.
- Frontend TypeScript de Teuda remplace les pages JSX vides de main ; versions de main conservées (React 19, Router 7, Vite 8, oxlint) avec ajout de TypeScript. `npm run build` et `tsc --noEmit` passent.
- Charte appliquée : couleurs via `src/styles/tokens.css` (#24423B, #E5A17E), police Manrope, icônes PWA officielles de main.
- Routes de main sans écran livré conservées comme emplacements réservés (fiche, lecteur, import, revue, modification, administration).
- **Décision à prendre** : Flask (README et `requirements.txt` de main) ou FastAPI (livré par Teuda).
