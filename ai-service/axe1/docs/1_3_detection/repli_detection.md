# Repli de la détection des zones

Statut : **non déclenché** (porte G3, jeudi 17 décembre 2026, midi)

## Règle de déclenchement

Le repli remplace YOLOv8n si la mAP@0,5 de **validation** est **< 0,20** le jeudi 17 décembre à 12 h (cahier des charges v5.0, §7.5). Entre 0,20 et 0,40, YOLOv8n est conservé et amélioré (imgsz 800, plus de données, seuils par classe).

## Mesure à la porte G3

Données : lot synthétique 1.1 « lot60b » (60 couvertures + leur scan simulé, 150 dpi), découpé par document source, graine 42 : 42 / 9 / 9 documents, soit 84 / 18 / 18 images. Un scan est toujours dans le même jeu que sa source.
Entraînement : YOLOv8n COCO, réglages de `configs/yolo.yaml` (imgsz 640, batch 8), CPU i5-6200U, arrêt anticipé à l'époque 98 (meilleure : 78), 1,22 h.
Mesure : `yolo detect val` (Ultralytics). Le chiffre officiel reste celui de `metrics.py` (3.4).

| Détecteur | Jeu | mAP@0,5 | AP titre | AP auteurs | AP encadrants | AP annee | mAP@0,5:0,95 |
|---|---|---|---|---|---|---|---|
| YOLOv8n lot60b_v1 | val (18) | **1,000** | 1,000 | 1,000 | 1,000 | 1,000 | 0,898 |
| YOLOv8n lot60b_v1 | test (18) | 1,000 | 1,000 | 1,000 | 1,000 | 1,000 | 0,908 |
| Référence lot60_v1 (arrêté à l'époque 27) | val lot60 | 1,000 | | | | | 0,819 |

Temps d'inférence : 150 à 250 ms par page sur CPU.
Poids : `detecteur_yolov8n_lot60b.pt`, SHA-256 `a6ef61d060bbc69602e29be41fcf72b3695d560c8d356bc98b6120d65c0f3fca`.

**Décision : YOLOv8n est conservé, le repli n'est pas déclenché** (1,000 ≫ 0,20).

## Limites de cette mesure (à lire avant de citer le chiffre)

- Pages **synthétiques**, mises en page très régulières, 18 images par jeu : la mAP de 1,0 ne dit rien de la performance sur les vrais scans. Le vrai test sera une première série de pages réelles annotées.
- Images à 150 dpi au lieu des 200 dpi du contrat.
- Défauts d'annotation du lot : la boîte `annee` englobe parfois le libellé « Année académique » (AP@0,5:0,95 de 0,853 sur ces pages contre 0,973 quand la boîte ne contient que les chiffres) ; la boîte `titre` inclut parfois « THÈME : » (pas d'effet mesurable). Recommandation transmise à 1.1 : n'encadrer que les chiffres de l'année, comme le dit le guide.

## Méthode de repli (prête, non utilisée)

1. Gabarits : k-moyennes (k = 8) sur les boîtes normalisées des pages d'entraînement.
2. Descripteurs : MobileNetV3-Small pré-entraîné sur ImageNet, page en 224 px.
3. Régression logistique pour choisir le gabarit, ridge pour corriger ses coordonnées, régression logistique par classe pour la présence.
4. Sortie identique à YOLO, avec `methode_detection = "repli"` (`fallback/regression_zones.py`).

À réexaminer si la mAP sur les premières pages réelles tombe sous 0,20.
