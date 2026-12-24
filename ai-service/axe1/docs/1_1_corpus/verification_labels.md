# README : `verifier_labels.py`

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
| `DUPLICATE_*` / `UNMATCHED_ANNOTATION_ID` / `MISSING_ANNOTATION_FOR_DOC` | Erreur | Doublon d'identifiant ou désalignement entre manifeste et annotations. |
| `INVALID_DOC_CLASS` / `MISSING_CLASSES` | Erreur | Classe hors `{memoire, autre}` ou classe absente du corpus. |
| `INVALID_ZONE_LABEL` / `INVALID_BBOX` / `MISSING_MEMOIRE_ZONES` | Erreur | Label inconnu, `bbox` non normalisée/nulle ou zone manquante sur un mémoire. |
| `DATA_LEAKAGE_ACROSS_SPLITS` / `GROUP_LEAKAGE_ACROSS_SPLITS` | Erreur | Chevauchement d'identifiants ou de groupes sources entre splits. |
| `CLASS_IMBALANCE` / `MISSING_CLASS_IN_SPLIT` / `MISSING_TRANSCRIPTION` | Avertissement | Déséquilibre (< 20 %), classe absente d'un split ou transcription manquante. |
## 7. Corpus au format des contrats (ajout du 18/12/2026)

Le corpus produit par `construire_corpus.py` suit `commun/contrats.py` : `doc_id` au lieu de `document_id`, boîtes en pixels (`x0, y0, x1, y1`, classes en capitales) et découpage dans `corpus/splits/decoupage.json`. `convertir_contrats` traduit ces fichiers vers le format ci-dessus sans changer une seule règle de l'audit, et une commande les lit directement (depuis `ai-service/axe1`, avec `D=$MNEMIA_AXE1_DONNEES`) :

```
python -m sous_axe_1_1_corpus.controles.verifier_labels --documents $D/corpus/manifest/documents.json \
    --annotations $D/corpus/manifest/annotations.json --decoupage $D/corpus/splits/decoupage.json \
    --transcriptions $D/corpus/transcriptions --sortie <dossier des rapports>
```

Code de sortie 0 si le statut est `VALIDE`, 1 sinon. Tests : `tests/test_verifier_labels.py`.

### Résultat sur le corpus régénéré le 18/12

Corpus de 572 documents régénéré par `construire_corpus.py`, audit sur les 490 documents du développement (le test scellé est retiré du corpus de travail) : **statut VALIDE, 0 erreur**.

| Contrôle | Résultat |
|---|---|
| Documents du manifeste, annotations, documents labellisés | 490, 490, 490 |
| Classes | `autre` 264 (53,9 %), `memoire` 226 (46,1 %) : les deux présentes, aucune sous 20 % |
| Splits | entraînement 392 (211 autre, 181 mémoire), validation 98 (53 autre, 45 mémoire) ; aucune fuite d'identifiant ni de groupe |
| Modalités | 287 numériques, 203 scans |
| Zones | 226 de chaque classe, soit les quatre zones sur chacun des 226 mémoires |
| Transcriptions | une par document |
| Avertissements | 264, tous `INCOMPLETE_AUTRE_ZONES` : un document « autre » n'a pas de page de garde de mémoire, donc pas de zone, ce qui est attendu |

Rapport complet : `resultats/1_1_corpus/coherence_labels_20261218.json`.
