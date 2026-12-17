# Dictionnaire des classes et provenance du corpus

**Projet :** MNEMIA · Axe 1, sous-axe 1.1 · Jour 1 (16 décembre 2026)
**Responsable :** TSAGUE TIP Nydhelle
**Statut :** brouillon à valider par l'équipe (les points « à confirmer » ne sont pas inventés, ils attendent une décision)

## 1. Colonnes concernées dans `manifest.csv`

| Colonne | Valeurs permises | Rôle |
|---|---|---|
| `document_type` | `memoire`, `autre`, `incertain` (vide tant que non étiqueté) | classe de vérité terrain |
| `source_kind` | `synthetic` pour tout le corpus (`real` est interdit dans ce projet) | provenance |

Les valeurs sont celles contrôlées par `verifier_manifeste.py`. Toute autre valeur est une erreur.

## 2. Définition des classes

| Classe | Définition proposée | À confirmer |
|---|---|---|
| `memoire` | Document synthétique imitant un mémoire académique, dont la page de garde porte les quatre zones THEME, AUTEURS, ENCADRANTS et ANNEE (zones à détecter au Jour 3). | Les mémoires sans l'une des quatre zones restent-ils des `memoire` ? |
| `autre` | Tout autre document synthétique du corpus : il ne correspond pas à la définition de `memoire`. | Liste des types de documents « autre » réellement générés. |
| `incertain` | Statut transitoire pour un document qu'on ne peut pas trancher. **Il doit disparaître avant la création des splits** : le script de splits n'accepte que `memoire` et `autre`. | Qui tranche, et sous quel délai. |

## 3. Règles d'étiquetage

1. Un seul `document_type` par `document_id`.
2. Des copies exactes (même `document_id`) reçoivent la même classe.
3. L'étiquette vient de la façon dont le document a été généré, pas d'une impression visuelle. Si la génération ne permet pas de décider, le document est `incertain`, puis tranché.
4. Un fichier `illisible`, `protege` ou `fichier_vide` n'est pas étiqueté et n'entre pas dans les splits.
5. Aucune étiquette n'est déduite d'un nom de personne.

## 4. Provenance synthétique

| Élément | Valeur |
|---|---|
| Documents réels ou données personnelles | aucun (règle du corpus) |
| Outil ou méthode de génération | à compléter |
| Date de génération | à compléter |
| Graine aléatoire | à compléter |
| Personne ayant généré chaque lot | à compléter |

## 5. Correspondance avec le dépôt des splits

| Manifeste (`manifest.csv`) | Splits (`documents.json`) | Remarque |
|---|---|---|
| `document_id` (forme `DOC-` + 16 caractères) | `doc_id` | doivent être identiques |
| `document_type` | `label` | `incertain` est exclu |
| aucune colonne | `group_id` | à définir avec le responsable des splits |
| `split` | sortie du script | rempli après les splits |

## 6. Contrôles avant livraison

- [ ] `verifier_manifeste.py` donne `Erreurs : 0` sur le manifeste fusionné
- [ ] aucun `document_type` vide parmi les fichiers lisibles
- [ ] aucun `incertain` restant
- [ ] `source_kind` vaut `synthetic` partout
- [ ] les deux classes sont présentes
- [ ] le dictionnaire a été relu et validé par l'équipe
