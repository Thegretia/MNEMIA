# YOLOv8n entraîné sur les annotations V1 (TCHAKOENG FRANKY, 21/12)

Premier détecteur de l'axe entraîné sur de vraies couvertures. Notebook : `notebooks/1_3_tchakoeng_entrainement_yolov8n.ipynb` (sorties retirées, elles montraient de vraies pages). Réglages, courbe et bilan : `resultats/1_3_detection/yolov8n_v1/`. Annotations : [annotations_v1_gel.md](annotations_v1_gel.md).

## Entraînement

| Élément | Valeur |
|---|---|
| Modèle de départ | `yolov8n.pt` (COCO), Ultralytics 8.4.251, PyTorch 2.14.1, GPU T4 |
| Réglages | image 960, lot 16, 100 époques, patience 30, graine 42, sans retournement, rotation ± 3° |
| Pages | 155 en entraînement, 27 en validation, aucun document commun |
| Meilleure époque | 88 (critère d'Ultralytics) |
| `best.pt` (SHA-256) | `084aa6f90ed38b5c0186bfea56b505adea0bbabc0698b48343b771a2fec194bc` |

## Résultats sur la validation (27 pages)

| Classe | AP@0,5 |
|---|---|
| theme | 1,000 |
| auteurs | 0,916 |
| encadrants | 1,000 |
| annee | 0,960 |
| **mAP@0,5** | **0,969** (cible 0,40) |

## Ce que ce chiffre prouve, et ce qu'il ne prouve pas

- **Le jeu est mixte.** Le bilan le déclare « réel », mais les pages vues dans les planches d'Ultralytics se répartissent en vraies couvertures (identifiants jusqu'à 125 environ) et couvertures d'universités fictives (de 126 à 182). La validation compte 17 vraies pages et 10 fictives : la mAP sur vraies pages seules n'est pas connue. Les pages fictives étant plus régulières, elle est probablement plus basse que 0,969.
- **La validation a servi à choisir l'époque.** Le score est donc optimiste. Une mesure sur un lot réel jamais vu reste à faire.
- **27 pages, c'est peu.** Une seule zone manquée change l'AP d'une classe de plusieurs points.

## Points à régler par l'équipe des données

1. Les identifiants `MNM-000001` à `MNM-000182` de ce jeu sont ceux du corpus synthétique (plage 000001 à 199999). Les vraies pages doivent passer dans la plage 400001 à 499999 avec le registre privé (`commun.corpus.RegistreIdentifiants`), et les pages fictives dans celle des lots (200001 à 299999).
2. Les documents d'entraînement et de validation de ce modèle doivent être exclus de tout lot réel scellé. Sinon l'évaluation finale mesure des pages déjà apprises.
3. La mAP doit être donnée séparément sur les 17 vraies pages de validation.

## Usage et confidentialité

Les poids ont appris de vraies pages : ils restent dans le dossier privé (`modeles/detection/yolov8n_v1/best.pt`) et ne sont pas versés dans GitHub. Leur publication est une décision du responsable d'axe, qui doit aussi tenir compte de la licence AGPL-3.0 d'Ultralytics ([licences.md](../licences.md)). Les images de prédiction, les planches et l'archive des annotations restent privées.

Refaire les statistiques sur un nouveau jeu :

```bash
python -m sous_axe_1_3_detection.format_yolo.stats_annotations --images IMAGES --labels LABELS --version v2 --out DOSSIER_PRIVE
```
