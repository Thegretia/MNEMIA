# Fusion, calibration et choix du seuil sur validation (MobileNetV3 + GRU)

Module de pilotage pour la classification multimodale `memoire` / `autre`. Il combine les scores des branches image (`MobileNetV3`) et texte (`GRU`), calibre les probabilités uniquement sur `validation`, sélectionne un seuil motivé, puis verrouille la configuration dans `fusion_seuil_config.json` avec une empreinte SHA-256 afin de garder le jeu de `test` scellé.

## Rôle et périmètre
- **Responsable :** EVENGUE Philomene
- **Entrées attendues :** `doc_ids_val`, `score_cnn_val`, `score_gru_val`, `y_val` (labels binaires `0` = `autre`, `1` = `memoire`)
- **Règle de sécurité :** aucun réglage ni ré-optimisation sur `test` ; l'inférence sur `test` est bloquée par défaut (`allow_sealed_test=False`).

## Fichiers générés
- `fusion_seuil_config.json` : configuration figée (`locked=true`, `test_sealed=true`, poids, biais, paramètres de calibration, seuil et `config_sha256`).
- `rapport_fusion_validation.json` : métriques comparatives (CNN seul, GRU seul, fusion brute à `0.50`, fusion calibrée au seuil retenu) et échantillon de la grille de seuils.
- `justification_seuil.txt` : synthèse lisible motivant le seuil retenu.

## Points de vigilance
- Lappariement est strictement cloisonné par doc_id (aucun match croisé entre documents).

- AP@0,5 est calculé par interpolation en escalier décroissant sur l ensemble des prédictions triées par confiance, tandis que TP/FP/FN/F1 sont évalués à chaque seuil filtré.

## Utilisation rapide
```python
from pathlib import Path
import numpy as np
from piloter_fusion_validation import appliquer_fusion_et_seuil, piloter_sur_validation

rng = np.random.default_rng(123)
n = 200
ids = [f"doc_{i:04d}" for i in range(n)]
y = rng.integers(0, 2, size=n)
s_cnn = np.clip(y * 0.55 + rng.normal(0.25, 0.20, size=n), 0.0, 1.0)
s_gru = np.clip(y * 0.65 + rng.normal(0.20, 0.18, size=n), 0.0, 1.0)

out_dir = Path("sorties_fusion_validation")
piloter_sur_validation(
    doc_ids_val=ids,
    score_cnn_val=s_cnn,
    score_gru_val=s_gru,
    y_val=y,
    weight_cnn=0.45,
    weight_gru=0.55,
    calibration_method="platt",
    criterion="f1",
    cost_fp=1.0,
    cost_fn=1.2,
    output_dir=out_dir,
    overwrite_locked_config=True,
)

preds = appliquer_fusion_et_seuil(
    doc_ids=ids,
    score_cnn=s_cnn,
    score_gru=s_gru,
    config=out_dir / "fusion_seuil_config.json",
    split_name="validation",
)

## Intégration dans la chaîne (18 décembre 2026)

Module : `sous_axe_1_2_classification/pilotage_fusion_validation.py`. Tests : `tests/test_evengue_evaluation.py`.

| | Contenu |
|---|---|
| Entrée | `resultats/1_2_classification/probabilites_hors_pli.json` (sortie de `experiences.py`), restreint au pli de validation de `decoupage.json` (98 documents, 45 mémoires), moyenné sur les graines 11, 22 et 33 |
| Branches | image : `classification.branche_image` de `configs/axe1.yaml` (`mobilenetv3_std_aug`) ; texte : `gru` |
| Labels | `documents.json` de la chaîne (`memoire` = 1) |
| Critère | F1 maximal sous un rappel d'au moins `classification.rappel_cible_reglage` (0,90) |
| Sortie | `resultats/1_2_classification/fusion_seuil_validation/` : `fusion_seuil_config.json` (verrouillé, SHA-256), `rapport_fusion_validation.json`, `justification_seuil.txt` ; aucun identifiant de document, aucun chemin machine |

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
python -m sous_axe_1_2_classification.pilotage_fusion_validation          # refuse d'écraser une configuration figée
python -m sous_axe_1_2_classification.pilotage_fusion_validation --ecraser # re-figer volontairement
```

Résultat sur la validation (poids 0,5 / 0,5, Platt) : seuil 0,55, F1 = 1,000, rappel = 1,000, Brier = 0,099 ; MobileNetV3 seul au même seuil : F1 = 0,606 ; GRU seul : F1 = 1,000.

Place dans la chaîne : la décision du pipeline reste celle de `fusion.py` (`fusion_calibree.json` : Platt hors pli sur les 490 documents, poids image 0,0 choisi par perte logarithmique). Ce module en est le contrôle indépendant, limité à la validation ; sa configuration figée est celle qu'applique la recette O1 de `integration_recette/recette_o1_test_scelle.py`. Les deux concordent sur le constat principal : la branche texte porte la décision.

Le fichier `resultats/1_2_classification/scores_val_noumedem_portrait_320x224.csv`, livré avec la tâche, contient les scores de validation de la variante MobileNetV3 `portrait_320x224` de NOUMEDEM (AUC 0,767), et non ceux de la variante retenue : il est conservé comme trace, pas comme entrée.
