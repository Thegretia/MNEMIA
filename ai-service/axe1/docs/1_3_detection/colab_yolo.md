# Entraîner sur Google Colab (GPU gratuit)

**Uniquement avec des pages synthétiques ou factices (niveau N0).** Les pages réelles (N2) ne vont pas sur Colab ni Kaggle sans accord écrit du département et anonymisation préalable.

Exécution → Modifier le type d'exécution → GPU T4, puis, cellule par cellule :

```python
!git clone https://github.com/<organisation>/archivage-memoires.git
%cd archivage-memoires
!pip -q install -r sous_axe_1_3_detection/yolo/requirements.txt

# Sauvegarde sur Drive : une session Colab peut s'arrêter à tout moment (risque R10)
from google.colab import drive; drive.mount('/content/drive')

!python sous_axe_1_3_detection/yolo/contract_to_yolo.py --copy \
    --annotations data/synthetic/annotations.json --splits-dir data/synthetic/splits \
    --images-dir data/synthetic/pages --out /content/data_yolo
!python sous_axe_1_3_detection/yolo/train_yolo.py --data /content/data_yolo/data.yaml \
    --device 0 --project /content/drive/MyDrive/runs_1_3
```

Reprise après coupure :

```python
!python sous_axe_1_3_detection/yolo/train_yolo.py --data /content/data_yolo/data.yaml \
    --resume /content/drive/MyDrive/runs_1_3/yolov8n_zones/weights/last.pt
```

Les chemins `data/synthetic/...` dépendent de ce que publie le sous-axe 1.1 : à ajuster.
Les poids pré-entraînés sur le synthétique peuvent ensuite servir de point de départ en local sur les vraies pages :
`python train_yolo.py --data <data_yolo_reel>/data.yaml` avec `model: <chemin>/best.pt` dans `configs/yolo.yaml`.
