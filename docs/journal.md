# Journal du projet

Décisions, points de contrôle, changements, résultats mesurés et problèmes rencontrés. Pour l'axe 1, chaque décision est détaillée (contexte, options, critère, résultat chiffré, choix, alternative écartée) dans `ai-service/axe1/docs/journal_decisions.md`, et les règles écrites avant les mesures dans `ai-service/axe1/docs/regles_decision.md`. Les chiffres ci-dessous viennent des fichiers de `ai-service/axe1/resultats/` ; ils sont mesurés sur la validation du corpus synthétique, pas sur le test scellé.

## Axe 1 : synthèse des décisions

| Réf. | Décision | Résultat mesuré | Choix |
|---|---|---|---|
| D1 | Seuil de doublons | 12 paires injectées retrouvées, 560 groupes | seuil 0,0482 |
| D2 | Découpage et scellement | 82 documents au test, 490 au développement, aucun groupe partagé | 5 plis groupés et stratifiés |
| D3 | Prétraitement OCR des scans | test de permutation unilatéral sur 50 documents de confirmation, p = 0,0058 | normalisation du fond |
| D5 | Branches de classification | AUC sur 15 mesures : TF-IDF 1,000 ; GRU 1,000 ; pixels 0,856 ; MobileNetV3 sans préentraînement 0,583 | TF-IDF et pixels ; GRU et MobileNetV3 livrés et mesurés |
| D6 | Fusion et seuil | AUC 1,0 pour toutes les options, p = 1,0 | branche seule, seuil 0,5095 |
| D7 | Marge de recadrage | 0,979 de champs exacts contre 0,925 sans marge, McNemar p = 1,4 x 10^-10 | 0,005 |
| D9 | Moteur OCR | CER 0,0087 (Tesseract) contre 0,0601 (EasyOCR), n = 92 | Tesseract |
| D10 | Détecteur | mAP@0,5 : heuristique 0,974 ; YOLOv8n 0,998 à 1,0, écart non significatif | heuristique (licence permissive) |
| D11 | Bout en bout | 0,951 de champs exacts (IC 0,916 à 0,982, 45 mémoires) ; 0,30 s par page | gel de v0.5.0 |
| D12 | Pages lues | exactitude inchangée, 0,951 | deux pages pour classer, dix pour le résumé |
| D13 | Rescellement du test | archive d'origine perdue, régénération non reproductible octet pour octet | rescellé le 19 décembre, validé par LINAMOU |
| D16 à D18 | Contenu de v1.0 | transfert ImageNet 0,890 d'AUC contre 0,856 pour les pixels, p = 0,079 | v1.0.0 : GRU et MobileNetV3-Large |
| D19 à D21 | Vraies couvertures | 0,976 de champs exacts contre 0,968, 226 mémoires synthétiques, p = 0,065 | v1.1.0 candidate, à mesurer sur les vrais mémoires |

## Axe 1 : points de contrôle

| Date | Point | État |
|---|---|---|
| 16 décembre 2026 | Sous-axe 1.1, corpus et test scellé | empreinte publiée |
| 17 décembre 2026 | Sous-axe 1.2, classification | v0.5.0 figée |
| 18 décembre 2026 | Sous-axe 1.3, détection | heuristique retenue, YOLOv8n mesuré |
| 19 décembre 2026 | Sous-axe 1.4 et intégration | commande unique exécutable depuis un clone neuf |
| 20 décembre 2026 | Recette sur le test scellé | à faire : promotion de v1.0.0 et autorisation nominative (`ai-service/axe1/docs/recensement_taches.md`, R6) |
| 21 décembre 2026 | Intégration des travaux en attente | PR #87 à #94, #67, #72, #73 et #75 fusionnées, 741 tests |

## Axe 1 : problèmes rencontrés

- Archive du test scellé du 16 décembre perdue ; rescellement proposé (D13).
- Poids ImageNet de MobileNetV3 inaccessibles depuis l'environnement de calcul jusqu'au 19 décembre ; la branche image a d'abord été mesurée sans préentraînement.
- Sur le corpus synthétique, la branche texte sépare parfaitement les classes : la règle de fusion donne un poids nul à l'image, ce qui ne dit rien des vrais mémoires.

## 17 déc. 2026 · Sous-axe 1.3 · Porte G3 (décision de repli)
- YOLOv8n entraîné sur le lot synthétique 1.1 « lot60b » (60 couvertures + 60 scans simulés, 84/18/18 images, découpage par document source).
- mAP@0,5 : val 1,000 ; test 1,000 (mAP@0,5:0,95 : 0,898 / 0,908). Seuil de repli 0,20 : **repli non déclenché**.
- Limite : données synthétiques régulières ; à confirmer sur des pages réelles annotées. Détail : `ai-service/axe1/docs/1_3_detection/repli_detection.md`.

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
