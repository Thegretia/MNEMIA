# Prétraitement d'image pour YOLOv8n

Sous-axe `1.3`, tâche du jour 3 : « Optimiser le prétraitement image et fournir les variantes utiles à YOLOv8n ».
Code : `sous_axe_1_3_detection/pretraitement_yolo.py`. Tests : `tests/test_pretraitement_yolo.py`.

## Ce qui est déjà fait par Ultralytics, et donc pas refait ici

Ultralytics redimensionne chaque page à `imgsz` (640 dans `configs/yolo.yaml`) en conservant le ratio
(letterbox, bandes grises) et convertit les boîtes lui-même, à l'entraînement comme à la prédiction. Les
rotations, translations et échelles sont réglées dans `configs/yolo.yaml`. Il n'y a donc rien à gagner à
refaire un redimensionnement, et le refaire à la main risquerait de décaler les boîtes.

Les variantes proposées sont donc uniquement **photométriques** : elles changent les valeurs des pixels,
jamais leur position. Les boîtes et les fichiers d'étiquettes restent exactement valables, ce qui est
vérifié par `test_jeu_derive_garde_etiquettes_et_taille`.

## Variantes

| Nom | Transformation | Pourquoi l'essayer |
|---|---|---|
| `aucun` | aucune | référence, comparaison de toutes les autres |
| `gris_autocontraste` | niveaux de gris, étirement des percentiles 1 à 99 % | pages pâles ou peu contrastées |
| `clahe` | niveaux de gris, égalisation locale (clip 2,0, grille 8 x 8) | texte fin ou inégalement encré |
| `fond` | division par le fond estimé (`normaliser_fond` de `commun/pretraitement_image.py`) | ombres et dérive de lumière des scans |
| `fond_clahe` | `fond` puis `clahe` | cumule les deux effets |
| `otsu` | binarisation d'Otsu | test seulement : perd les traits fins et les aplats |

Chaque variante prend une image RGB `uint8` et renvoie une image RGB `uint8` de même taille (trois
canaux identiques pour les variantes en niveaux de gris, car YOLOv8n attend trois canaux).

## Règles

1. **Même variante partout.** Entraînement, validation et inférence utilisent la même variante. Un modèle
   entraîné sur `clahe` et appelé sur des pages brutes perd en précision.
2. **Le test scellé n'est jamais traité.** `deriver_jeu_yolo` refuse tout jeu autre que `train` et `val`.
3. **Réglages figés avant la comparaison.** Les paramètres (clip CLAHE, percentiles) sont des constantes du
   module. On compare des variantes, on ne règle pas les paramètres sur la validation.
4. **Graine fixée** (42, comme `configs/yolo.yaml`) et mêmes plis pour toutes les variantes.
5. **Données synthétiques seulement** sur Colab. Les pages réelles restent en local (niveau N2).

## Mode d'emploi

Depuis `ai-service/axe1`, après avoir produit le jeu YOLO de référence :

```bash
python -m sous_axe_1_3_detection.yolo.contract_to_yolo --corpus --out ../donnees_yolo/aucun --copy
python -m sous_axe_1_3_detection.pretraitement_yolo --data ../donnees_yolo/aucun --variante clahe --out ../donnees_yolo/clahe
python -m sous_axe_1_3_detection.pretraitement_yolo --data ../donnees_yolo/aucun --variante fond --out ../donnees_yolo/fond
# idem pour gris_autocontraste, fond_clahe, otsu
```

Puis un entraînement par jeu, avec les mêmes réglages :

```bash
python sous_axe_1_3_detection/yolo/train_yolo.py --data ../donnees_yolo/clahe/data.yaml
python sous_axe_1_3_detection/yolo/eval_map.py ...   # voir docs/1_3_detection/yolo.md, étape 5
```

À l'inférence, appliquer la même variante à l'image RGB avant l'appel du modèle :

```python
from sous_axe_1_3_detection.pretraitement_yolo import appliquer
image = appliquer(image_rgb, "clahe")   # puis Detecteur.detecter(image)
```

Le branchement dans `Detecteur` (paramètre optionnel `pretraitement`) est à faire par le responsable de
`detecteur.py`, une fois la variante retenue.

## Protocole de comparaison

- Mesure : mAP@0,5 global et AP par classe sur la **validation**, mémoires seulement (comme `eval_map.py`).
- Une variante n'est retenue que si elle dépasse `aucun` d'au moins 0,02 de mAP@0,5, ou si elle améliore
  l'AP de `annee` sans dégrader les autres classes. En dessous, la différence est du bruit : la validation
  ne compte que 45 mémoires.
- Les entraînements sont répétés sur les trois graines déjà utilisées (11, 22, 33), la moyenne est comparée.
- Si `annee` reste faible, essayer `imgsz` 800 avant d'ajouter des variantes.

## Résultats

Non mesurés au moment de la rédaction : les entraînements se font sur GPU avec le jeu YOLO du corpus,
côté Aelle (pilote de l'entraînement). Les valeurs sont à reporter ici après les essais, avec le commit
et les graines.

| Variante | mAP@0,5 | AP titre | AP auteurs | AP encadrants | AP année |
|---|---|---|---|---|---|
| `aucun` | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| `gris_autocontraste` | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| `clahe` | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| `fond` | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| `fond_clahe` | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
| `otsu` | non mesuré | non mesuré | non mesuré | non mesuré | non mesuré |
