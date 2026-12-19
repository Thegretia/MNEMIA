# Grille d'évaluation par classe et seuils de confiance de la détection

```markdown
# Grille d'évaluation par classe et analyse des seuils (YOLOv8n)

Module d'évaluation pour la détection des quatre zones documentaires avec **YOLOv8n** : `0: THEME`, `1: AUTEURS`, `2: ENCADRANTS`, `3: ANNEE`. Il apparie les boîtes prédites aux boîtes de référence par `doc_id` et IoU, calcule les métriques par classe et balaie une grille de seuils de confiance.

## Rôle et périmètre
- **Responsable :** EVENGUE Philomene
- **Entrées attendues :** listes de `BoxRecord` pour les prédictions (avec `confidence`) et la vérité terrain (coordonnées `[x1, y1, x2, y2]` normalisées dans `[0, 1]`, convertibles depuis YOLO via `yolo_to_xyxy`).
- **Critère de suivi :** compare `mAP@0,5` global au seuil cible (`0.40` par défaut) et signale si un fallback doit être documenté.

## Fichiers générés
- `grille_metriques_par_classe.csv` : grille complète (`class_id`, `class_name`, `conf_threshold`, `gt_count`, `pred_count`, `tp`, `fp`, `fn`, `precision`, `recall`, `f1`, `ap_0_5`).
- `analyse_seuils_confiance.json` : `mAP@0,5` global, AP par classe, meilleur seuil global, meilleur seuil par classe et indicateur de fallback.
- `resume_evaluation_classes.txt` : résumé console/rapport des performances par zone.

## Utilisation rapide
```python
from evaluation_zones_yolo import BoxRecord, build_evaluation_grid, yolo_to_xyxy

gt = [
    BoxRecord("doc_001", 0, yolo_to_xyxy(0.5, 0.2, 0.6, 0.1)),
    BoxRecord("doc_001", 1, yolo_to_xyxy(0.5, 0.4, 0.5, 0.08)),
    BoxRecord("doc_001", 2, yolo_to_xyxy(0.5, 0.6, 0.5, 0.08)),
    BoxRecord("doc_001", 3, yolo_to_xyxy(0.5, 0.85, 0.2, 0.06)),
]
preds = [
    BoxRecord("doc_001", 0, yolo_to_xyxy(0.5, 0.21, 0.6, 0.1), confidence=0.88),
    BoxRecord("doc_001", 1, yolo_to_xyxy(0.5, 0.4, 0.5, 0.08), confidence=0.72),
    BoxRecord("doc_001", 2, yolo_to_xyxy(0.5, 0.62, 0.5, 0.08), confidence=0.41),
    BoxRecord("doc_001", 3, yolo_to_xyxy(0.5, 0.85, 0.2, 0.06), confidence=0.91),
]

summary = build_evaluation_grid(preds, gt, iou_threshold=0.5, map_target=0.40)

## Intégration dans la chaîne (18 décembre 2026)

Module : `sous_axe_1_3_detection/evaluation_zones_yolo.py`. Tests : `tests/test_evengue_evaluation.py`.

| | Contenu |
|---|---|
| Prédictions | `resultats/1_3_detection/predictions_validation_<détecteur>.json` (`{doc_id: [boîtes]}`, sortie de `experiences_detection.py`) ou un `predictions.json` au contrat (bloc `detection.boites`) ; boîtes en pixels `x0, y0, x1, y1`, classes `THEME`, `AUTEURS`, `ENCADRANTS`, `ANNEE` |
| Vérité | `annotations.json` de la chaîne, mémoires du pli de validation (45) ; coordonnées divisées par la largeur et la hauteur de la page |
| Paramètres | `detection.seuil_iou` (0,5) et `detection.map_cible` (0,40) de `configs/axe1.yaml` |
| Sortie | `resultats/1_3_detection/grille_seuils_<détecteur>/` : `grille_metriques_par_classe.csv`, `analyse_seuils_confiance.json`, `resume_evaluation_classes.txt` ; aucun identifiant |

```bash
python -m sous_axe_1_3_detection.evaluation_zones_yolo --detecteur heuristique
python -m sous_axe_1_3_detection.evaluation_zones_yolo --detecteur yolov8n_graine_11
```

| Détecteur (validation) | mAP@0,5 | Seuil global | F1 macro |
|---|---|---|---|
| heuristique (repli retenu) | 0,974 | 0,50 | 0,983 |
| YOLOv8n, graine 11 | 1,000 | 0,25 | 0,992 |

Ces grilles complètent `comparaison_detecteurs.json` : elles donnent, classe par classe, le seuil de confiance qui maximise F1. L'AP est calculée sur toutes les prédictions (premier seuil de la grille, 0,05).
