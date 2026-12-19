# Rapport d'exactitude O3 — OCR, extraction structurée et catalogue

Module d'évaluation pour la chaîne **OCR, extraction structurée et catalogue**. Il compare les champs extraits (`extraction.json` ou équivalent) à la vérité terrain par `doc_id`, calcule le taux de champs exactement corrects (global et par champ) et catégorise les erreurs pour produire le **Rapport d'exactitude O3**[cite: 3].

## Rôle et périmètre
- **Responsable :** EVENGUE Philomene[cite: 3]
- **Entrées attendues :** deux fichiers JSON (extractions et vérité terrain) indexables par `doc_id` ou `document_id`, exposant les champs `theme`, `auteurs`, `encadrants`, `annee` et, si présent, `resume`[cite: 3].
- **Règles de fidélité :** les champs absents sont laissés vides sans invention ; la cible d'exactitude est fixée à `>= 55 %`[cite: 3].

## Fichiers générés
- `rapport_exactitude_o3.json` : synthèse structurée (taux global, statuts des documents, exactitude par champ, effectifs par catégorie d'erreur).
- `rapport_exactitude_o3.txt` : rapport texte lisible avec indicateur d'atteinte de la cible.
- `erreurs_o3_detaillees.csv` : journal ligne à ligne des écarts (`doc_id`, `field`, `error_category`, `gt_value`, `pred_value`, `detail`).

## Catégories d'erreurs gérées
- `MANQUANT` : valeur attendue absente ou vide dans l'extraction.
- `HALLUCINATION_OU_SURPLUS` : valeur extraite alors que le champ est absent/vide en vérité terrain.
- `FORMAT_OU_CASSE` : contenu équivalent après normalisation mais écart de casse, accents, ponctuation ou séparateur.
- `TRONCATURE_OU_BRUIT_OCR` : recouvrement partiel des tokens (`>= 0.35` en Jaccard).
- `VALEUR_INCORRECTE` : désaccord franc avec la vérité terrain.
- `DOC_ORPHELIN` : `doc_id` présent dans l'extraction mais absent de la vérité terrain.

## Points de vigilance
- L'évaluation est strictement alignée par doc_id et rejette les doublons d'identifiants dans un même fichier.
- Pour resume, la comparaison reste stricte sur la copie exacte (les écarts de format/casse ne sont pas classés en FORMAT_OU_CASSE).

## Utilisation rapide
```python
from rapport_exactitude_o3 import compute_o3_accuracy_report

report = compute_o3_accuracy_report(
    predictions_path="extraction.json",
    ground_truth_path="gt_champs.json",
    output_dir="rapport_o3",
    target_accuracy=0.55,
)

## Intégration dans la chaîne (18 décembre 2026)

Module : `sous_axe_1_4_extraction/rapport_exactitude_o3.py`. Tests : `tests/test_evengue_evaluation.py`.

| | Contenu |
|---|---|
| Extraction | `extraction.json` au contrat : `documents[].champs.<nom>.valeur` (par défaut `resultats/1_4_extraction/extraction_validation.json`, 45 mémoires) ; les anciens formats `fields` ou champs à la racine restent lus |
| Vérité | `annotations.json` (`champs` : `theme`, `auteurs`, `encadrants`, `annee`, `resume`), restreint aux documents extraits |
| Égalité | celle de `commun.metriques.champ_exact` : Unicode NFC, espaces réduits, casse conservée, listes comparées dans l'ordre |
| Sortie | `resultats/1_4_extraction/rapport_exactitude_o3/` : `rapport_exactitude_o3.json` et `.txt` (agrégats), `erreurs_o3_detaillees.csv` (identifiant, champ, catégorie, valeurs ; corpus synthétique) |

```bash
python -m sous_axe_1_4_extraction.rapport_exactitude_o3
```

Résultat sur la validation : 214 champs exacts sur 225, soit 95,11 %, égal au chiffre O3 de bout en bout de la chaîne (`bout_en_bout_validation.json`, 0,951). Le module ajoute la répartition des 11 erreurs : 5 troncatures ou bruits d'OCR (résumé, encadrants), 2 écarts de casse ou de format (thème), 2 années manquantes, 2 valeurs incorrectes.
