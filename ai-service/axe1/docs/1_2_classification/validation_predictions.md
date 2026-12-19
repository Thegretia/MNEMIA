# Validation de `predictions.json` (classification) et appariement par `doc_id`

Tâche du 17/12/2026, sous-axe 1.2 (classification) : « Valider le schéma `predictions.json` et l'appariement des scores par `doc_id` ».

**Périmètre : classification uniquement.** Le fichier de détection est distinct ; il sera traité plus tard.

## 1. Fichiers

| Fichier | Rôle |
|---|---|
| `sous_axe_1_2_classification/verifier_predictions.py` | script de contrôle (schéma, règles, appariement) |
| `tests/test_verifier_predictions.py` | tests pytest (36) |
| `tests/fixtures/predictions/predictions_valide.json` | fixture conforme, construite à partir du schéma (valeurs fictives) |
| `contrats/predictions.schema.json` | schéma de référence du dépôt, **non modifié** |

Dépendance : `jsonschema` (à vérifier dans `requirements.txt`).

## 2. Utilisation

```bash
python ai-service/axe1/sous_axe_1_2_classification/verifier_predictions.py \
  --predictions ai-service/axe1/resultats/1_2_classification/predictions_validation_regle.json \
  --documents data/documents.json \
  --ids-attendus data/ids_validation.txt
```

| Option | Rôle |
|---|---|
| `--predictions` | fichier à contrôler (un seul à la fois) |
| `--documents` | défaut : `data/documents.json` s'il existe |
| `--ids-attendus` | fichier d'identifiants (un par ligne, ou CSV avec `doc_id` en 1re colonne) : le jeu à couvrir |
| `--split` | `train`, `val` ou `test` ; défaut : déduit du champ `jeu`. Sans effet si `documents.json` n'a pas de champ `split` |
| `--rapport-json` | écrit le rapport au format JSON |

Code de sortie : `0` sans erreur, `1` sinon (les avertissements ne bloquent pas).
Tests : `pytest ai-service/axe1/tests/test_verifier_predictions.py`.

## 3. Contrôles réalisés

**Erreurs**
- non-conformité au schéma (version du contrat, motif `^MNM-[0-9]{6}$`, types, énumérations) ;
- section `classification` absente ;
- section `detection` présente (elle va dans son propre fichier) ;
- score hors de [0, 1] ;
- `doc_id` en double ;
- prédiction dont le `doc_id` est absent de `documents.json` ;
- document du jeu attendu sans prédiction (si `--ids-attendus` ou split exploitable).

**Avertissements** (règles du CDC que le schéma n'impose pas)
- plus de 4 décimales ;
- `score_texte` null mais `score_fusion` ≠ `score_cnn` (la fusion doit se rabattre sur le CNN) ;
- `label_predit` incohérent avec `score_fusion` et `seuil` (convention `>= seuil` supposée) ;
- `modalites` incohérent avec des scores null ;
- `modeles` vide ;
- documents sans prédiction quand aucun jeu attendu n'est défini.

**Aide au diagnostic** : pour une prédiction orpheline, le script propose la correspondance quand l'écart vient de la casse, de l'extension, ou d'un ancien identifiant `DOC-<16 premiers caractères du sha256>` retrouvé via le `sha256` de `documents.json`.

## 4. Constats

- Le schéma du dépôt diffère du CDC §8.3 (objet racine avec `version_contrat`, scores imbriqués dans `classification`, pas de décision `a_verifier`, `modeles` libre au lieu de `versions`). Le dépôt fait foi pour ce contrôle.
- Le schéma est permissif : seul `doc_id` est obligatoire dans un document, les champs inconnus sont acceptés, les scores `score_cnn` et `score_texte` n'ont pas de bornes. Le script compense sans modifier le contrat.
- **Identifiants incohérents** (résolu le 18/12 : un seul format, `MNM-XXXXXX`, voir `docs/1_1_corpus/regles_identifiants.md`) : `regles_identifiants.md` définit `DOC-<sha256[:16]>`, alors que `predictions.schema.json` et `documents.schema.json` imposent `MNM-NNNNNN`. `correspondance_ids.csv` ne relie que `DOC-…` à `SYN-MEM-000x` (6 exemples), pas à `MNM-…`.
- `documents.json` n'a pas de champ `split` : le jeu à couvrir doit être fourni autrement.

## 5. Limites et points ouverts

- Le script n'a été exécuté que sur la fixture et des cas de test, **pas encore sur les fichiers réels** (`predictions_validation_regle.json`, `predictions_validation_plan.json`).
- À trancher avec l'équipe (issue `contrat`) : schéma d'identifiants de référence (`DOC-` ou `MNM-`), décision à trois états du CDC, renforcement du schéma (champs obligatoires, bornes des scores, `additionalProperties`).
- Source du split à brancher (`bilan_decoupage.json`, `manifest_fusionne.csv` ou autre), pour remplacer `--ids-attendus`.
- Convention `label_predit` vs `seuil` à confirmer avec `regles_decision.md`.
- Détection : fichier, schéma et contrôles à traiter séparément.
