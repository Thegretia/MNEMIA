# API — recherche (sous-axe 2.4)

Préfixe `/api/v1`. Authentification par cookie de session (voir `backend/README.md`). Erreurs : `{"detail": {"code", "message"}}`.

## `GET /api/v1/memoires`

Recherche par phrase libre et/ou filtres. **Les droits sont appliqués dans la requête SQL** : `total`, `items` et `/references` ne comptent que ce que l'appelant peut voir.

| Paramètre | Rôle |
|---|---|
| `q` | Phrase libre, 200 caractères max. Années, filières, encadrants et auteurs y sont reconnus et deviennent des filtres. |
| `theme`, `auteur`, `encadrant` | Mots (tous requis ; ordre libre pour les noms). Un filtre sans mot exploitable (ex. `%`) est refusé. |
| `annee` | Entier de 1990 à l'année suivante. |
| `filiere` | Code de filière existant, casse ignorée. |
| `statut` | **Personnel seulement** : `a_verifier`, `publie`, `depublie`, `archive`. |
| `acces` | **Personnel seulement** : `normal`, `confidentiel`, `embargo`. |
| `page`, `page_size` | Défaut 1 et 20 ; `page_size` ≤ 100. |

Un paramètre explicite **remplace** le critère de même famille trouvé dans `q`. Vide = absent.

Réponse `200` : `items[]` (`id, theme, resume, annee, filiere{code,libelle,affichage}, auteurs[], encadrants[], status, acces, embargo_until, created_at, pdf_url`), `total`, `page`, `page_size`, `interpretation{mots_cles, annees, filieres, auteurs, encadrants}` et, **pour le personnel seulement**, `counts{a_verifier, publie, depublie, archive, total}`. Aucune clé de stockage n'est jamais renvoyée ; `pdf_url` pointe vers la route PDF d'un autre lot (null sans PDF prêt).

Tri : score décroissant, puis année décroissante (sans année en dernier), puis `id`. Sans mot-clé : année puis `id`.

Erreurs : `401` non authentifié · `403 forbidden_filter` (statut/accès par un non-personnel, journalisé sans la saisie) · `422 bad_filter` · `422 bad_query` (> 200 caractères).

## `GET /api/v1/references`

`{"filieres": [{code, libelle, affichage}], "annees": [...]}` — filières actives ; années des seules fiches visibles par l'appelant, décroissantes.
