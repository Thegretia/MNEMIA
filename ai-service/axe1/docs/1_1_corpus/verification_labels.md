# README — `verifier_labels.py`

Audit automatisé du **corpus synthétique v1** (`manifest/documents.json`, `annotations.json`, `splits/`, `transcriptions/`) avant entraînement des modèles et scellement du jeu de test.

## 1. Objectif et critères vérifiés

* **Identité et origine :** `document_id` unique et cohérent entre `manifest/documents.json` et `annotations.json`, avec `source_kind == "synthetic"` obligatoire (aucune archive réelle ni donnée personnelle).
* **Classes et équilibre :** présence des classes `memoire` et `autre`, répartition par split (`train`, `validation`, `test`) et alerte si une classe représente moins de 20 % des exemples labellisés.
* **Zones et champs :** `bbox` au format `[xc, yc, w, h]` normalisé dans `[0.0, 1.0]` (`w > 0`, `h > 0`), 4 zones (`theme`, `auteurs`, `encadrants`, `annee`) attendues sur les `memoire`, et contrôle de `fields`.
* **Absence de fuite :** détection des `document_id` communs entre splits et des variantes d'un même document source (`source_doc_id`, `base_id`, `group_id`, `template_id`) réparties sur plusieurs splits.

## 2. Prérequis

* **Python 3.10+** (bibliothèque standard uniquement).

## 3. Entrées attendues

* `manifest/documents.json` : documents avec `document_id` et `source_kind: "synthetic"` (et optionnellement `split`, `pdf_type`, champ de groupe).
* `annotations.json` : annotations avec `document_id`, classe (`memoire` ou `autre`), `zones` (`[{label, bbox}]`) et optionnellement `fields`.
* `splits/` *(optionnel)* : listes d'identifiants `train`, `validation`/`val`, `test`/`test_sealed` (`.txt` ou `.json`).
* `transcriptions/` *(optionnel)* : fichiers `<document_id>.txt` ou `<document_id>.json`.

## 4. Exécution

```powershell
python sous_axe_1_1_corpus/controles/verifier_labels.py

from sous_axe_1_1_corpus.controles.verifier_labels import verify_corpus_labels

rapport = verify_corpus_labels(
    manifest_path="manifest/documents.json",
    annotations_path="annotations.json",
    splits_dir="splits",
    transcriptions_dir="transcriptions",
    report_json_path="rapport_coherence_labels.json",
    report_txt_path="rapport_coherence_labels.txt",
)

## 5. Sorties générées

* `rapport_coherence_labels.txt` : **Rapport de cohérence des labels** lisible (`VALIDE` ou `INCOHERENT`, comptages par classe, split, modalité PDF et zone, puis détail des erreurs et avertissements).
* `rapport_coherence_labels.json` : rapport structuré exploitable par vos scripts de pipeline et de protocole de corpus.

## 6. Codes d'erreur et d'avertissement principaux

| Code | Niveau | Signification |
| :--- | :--- | :--- |
| `INVALID_SOURCE_KIND` / `ANNOTATION_SOURCE_KIND_MISMATCH` | Erreur | `source_kind` différent de `"synthetic"`. |
| `DUPLICATE_*` / `UNMATCHED_ANNOTATION_ID` / `MISSING_ANNOTATION_FOR_DOC` | Erreur | Doublon d'identifiant ou désalignement manifeste ↔ annotations. |
| `INVALID_DOC_CLASS` / `MISSING_CLASSES` | Erreur | Classe hors `{memoire, autre}` ou classe absente du corpus. |
| `INVALID_ZONE_LABEL` / `INVALID_BBOX` / `MISSING_MEMOIRE_ZONES` | Erreur | Label inconnu, `bbox` non normalisée/nulle ou zone manquante sur un mémoire. |
| `DATA_LEAKAGE_ACROSS_SPLITS` / `GROUP_LEAKAGE_ACROSS_SPLITS` | Erreur | Chevauchement d'identifiants ou de groupes sources entre splits. |
| `CLASS_IMBALANCE` / `MISSING_CLASS_IN_SPLIT` / `MISSING_TRANSCRIPTION` | Avertissement | Déséquilibre (< 20 %), classe absente d'un split ou transcription manquante. |