# Recette finale O1 — Consolidation de la fusion sur test scellé

Module de recette pour la journée **Recette finale, test scellé et livraison**. Il vérifie l'intégrité SHA-256 de `fusion_seuil_config.json`, applique la fusion et la calibration figées sur les scores finaux MobileNetV3 et GRU alignés par `doc_id`, puis mesure le rappel final **O1** (cible `>= 0,85`) et produit la matrice de confusion[cite: 4].

## Rôle et périmètre
- **Responsable :** EVENGUE Philomene[cite: 4]
- **Prérequis :** autorisation explicite d'ouverture du test scellé (`autorisation_ouverture_test=True` et `autorise_par` renseigné), configuration verrouillée (`locked=True`), scores finaux CNN/GRU et vérité terrain du test[cite: 4].
- **Règle anti-fuite :** aucun ré-ajustement de poids, de calibration ou de seuil n'est effectué sur le test scellé[cite: 4].

## Entrées attendues

| Paramètre | Type | Format attendu | Rôle |
| :--- | :--- | :--- | :--- |
| `config_path` | `str \| Path` | JSON (`fusion_seuil_config.json`) avec `locked: true`, paramètres de fusion/calibration, `threshold` et `config_sha256` | Configuration figée validée sur `validation` |
| `cnn_test_path` | `str \| Path` | JSON : liste `[{"doc_id": "...", "<cnn_score_key>": 0.85}]` ou dict `{"doc_id": 0.85}` / `{"doc_id": {"score": 0.85}}` (ou conteneur `predictions` / `scores` / `documents` / `records`) | Scores finaux MobileNetV3 sur le test scellé |
| `gru_test_path` | `str \| Path` | JSON : même structure que `cnn_test_path` avec la clé `<gru_score_key>` (par défaut `score_texte`) | Scores finaux GRU sur le test scellé |
| `gt_test_path` | `str \| Path` | JSON : liste `[{"doc_id": "...", "label": "memoire"}]` (ou `document_type` / `y_true`, `0`/`1` ou chaîne) ou dict `{"doc_id": "memoire"}` | Vérité terrain du test scellé |
| `output_dir` | `str \| Path` | Chemin de dossier (défaut : `recette_o1_test_scelle`) | Répertoire de sortie des rapports et CSV |
| `autorisation_ouverture_test` | `bool` | `True` / `False` (défaut : `False`) | Verrou d'ouverture du test scellé |
| `autorise_par` | `str` | Chaîne non vide | Identité du valideur tracée dans le rapport |
| `cnn_score_key` | `str` | Clé JSON (défaut : `score_cnn`) | Nom du champ de score dans `cnn_test_path` |
| `gru_score_key` | `str` | Clé JSON (défaut : `score_texte`) | Nom du champ de score dans `gru_test_path` |
| `target_recall` | `float` | Flottant dans `[0, 1]` (défaut : `0.85`) | Seuil cible du rappel O1 |

## Fichiers générés
- `rapport_o1_test_scelle.json` : métriques O1, matrice de confusion `2x2`, trace d'autorisation, empreinte SHA-256 et contrôles d'alignement.
- `rapport_o1_test_scelle.txt` : synthèse lisible pour le dossier de recette.
- `predictions_test_scelle.csv` : détail par `doc_id` (`score_cnn`, `score_gru`, `score_fusionne_brut`, `probabilite_calibree`, `y_true`, `y_pred`, `outcome`).
- `erreurs_o1_test_scelle.csv` : extraction ciblée des faux positifs (`FP`) et faux négatifs (`FN`).

## Utilisation rapide
```python
from recette_o1_test_scelle import evaluer_recette_o1_test_scelle

rapport = evaluer_recette_o1_test_scelle(
    config_path="sorties_fusion_validation/fusion_seuil_config.json",
    cnn_test_path="test/scores_cnn.json",
    gru_test_path="test/scores_gru.json",
    gt_test_path="test/gt_labels.json",
    output_dir="recette_o1_test_scelle",
    autorisation_ouverture_test=True,
    autorise_par="Responsable Technique",
)