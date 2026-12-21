# Dictionnaire d'étiquettes et de champs (référentiel v0)

## Étiquettes de document
| Colonne | Valeurs | Sens |
|---|---|---|
| `document_type` | `memoire`, `autre` | **mémoire = 1 (positif), autre = 0 (négatif)** pour la classification. `incertain` n'est pas une étiquette : c'est une décision de sortie du modèle. |
| `source_kind` | `real`, `synthetic` | Provenance. Un document réel n'entre que s'il est autorisé. |
| `statut_verification` | `a_verifier`, `valide`, `ambigu`, `rejete` | `valide` exige `verifie_par`. `ambigu` exige une description dans `ambiguite`. |

## Champs de vérité terrain (documents `memoire` seulement)
Quatre zones, dans l'ordre figé des classes YOLO : `theme`, `auteurs`, `encadrants`, `annee`.
Pour chaque zone, deux colonnes :
- `<zone>_brut` : ce qui est écrit dans la boîte, recopié tel quel, **libellé inclus** (« THÈME : », « Année académique : »). C'est ce que l'OCR lit.
- `<zone>` : la valeur normalisée, sans libellé ni mise en forme parasite.

Règles de saisie :
1. Recopier sans corriger l'orthographe, dans `_brut`.
2. Plusieurs personnes : une valeur par personne, séparées par ` | `.
3. Zone absente de la page : laisser `_brut` et la valeur vides, et ne pas la lister dans `zones_presentes`.
4. `zones_presentes` : zones présentes séparées par `|` (ex. `theme|auteurs|annee`). Doit correspondre exactement aux boîtes du label YOLO de la page.
5. `annee` normalisée : `AAAA` ou `AAAA-AAAA`.
6. Un document `autre` n'a aucune zone et toutes les colonnes de zone vides.
7. Rien n'est inventé : en cas de doute, statut `ambigu` et une ligne dans `journal_ambiguites.csv`.

## Confidentialité
Le référentiel contient des noms de personnes : il reste dans l'espace privé. Sur GitHub : ce dictionnaire, le modèle, le script, et le résumé sans noms produit par `figer`.
