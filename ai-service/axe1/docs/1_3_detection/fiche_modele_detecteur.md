# Fiche modèle : détecteur des zones bibliographiques

| Champ | Valeur |
|---|---|
| Sous-axe | 1.3 Détection des zones |
| Version | v0.1 (à mettre à jour à chaque poids publiés) |
| Architecture | YOLOv8n (Ultralytics), initialisé sur COCO ; ou repli documenté (`docs/1_3_detection/repli_detection.md`) |
| Licence | AGPL-3.0 (imposée par Ultralytics, décision D-02) |
| Classes | 0 titre · 1 auteurs · 2 encadrants · 3 annee |
| Entrée | Page RGB rendue à 200 dpi ou photo redressée, redimensionnée à 640 px (800 si l'année est trop petite) |
| Sortie | Au plus une boîte par classe, `[x, y, w, h]` en pixels, score ; seuils par classe dans `configs/seuils_detecteur.json` |
| Poids | `weights/detecteur_yolov8n.pt`, SHA-256 dans `weights.lock.json` |

## Données d'entraînement

| Jeu | Pages réelles | Pages synthétiques | Par support (S1 / S2 / S3) |
|---|---|---|---|
| train | | | |
| val | | | |

## Réglages

Voir `configs/yolo.yaml` (graine 42). Matériel et durée d'entraînement :

## Résultats (validation, script eval_map.py ; officiel : metrics.py du 3.4)

| Classe | AP@0,5 | Seuil | Précision | Rappel |
|---|---|---|---|---|
| titre | | | | |
| auteurs | | | | |
| encadrants | | | | |
| annee | | | | |
| **mAP@0,5** | | | | |

Temps d'inférence CPU par page (médiane) :

## Limites connues

- Mises en page jamais vues (autres écoles, anciens gabarits).
- Petites zones (année) sur les photographies lointaines.
- Une seule boîte par classe : deux blocs d'encadrants séparés sont fusionnés à l'annotation.

## Données personnelles

Les pages réelles (niveau N2) ne quittent pas les machines locales désignées. Les poids publiés ne contiennent aucune image.
