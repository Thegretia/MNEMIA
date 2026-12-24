# Sous-axe 1.3 · Détection des zones bibliographiques

## Mise à jour du 18/12 : contrat et découpage de la chaîne

Les outils de `yolo/` lisent maintenant le corpus de la chaîne tel quel :

| Outil | Entrée acceptée en plus | Sortie |
|---|---|---|
| `common.load_annotations` | `annotations.json` de la chaîne (x0, y0, x1, y1 ; `THEME`…) | format interne `[x, y, w, h]`, classes `titre`… |
| `common.load_split_ids` | `decoupage.json` (`train`/`entrainement`, `val`/`validation`) | identifiants ; le test est refusé |
| `contract_to_yolo.py --corpus` | annotations, pages et découpage de `MNEMIA_AXE1_DONNEES` | jeu YOLO, mémoires seulement (`--fonds-autres` ajoute les « autre » au train) |
| `predict.py` | fichiers nommés `MNM-XXXXXX`, ou `--split decoupage.json --split-nom validation` | `predictions.json` au contrat (bloc `detection`, `--format contrat`, défaut) ; `--format liste` garde l'ancien format |
| `eval_map.py` | les deux formats de prédictions, `decoupage.json` | mAP@0,5 et AP par classe, mémoires seulement |

Un nom de fichier sans identifiant, ou un identifiant en double, est rejeté dans le rapport de `predict.py` ;
il n'est plus renommé. `make_toy_dataset.py` numérote ses pages à partir de `MNM-350001`.

Contrôle du 18/12 (`resultats/1_3_detection/yolo_depuis_corpus.json`) : `contract_to_yolo.py --corpus` produit
181 pages d'entraînement et 45 de validation, et les 226 fichiers d'étiquettes sont identiques à ceux de
`donnees_detection.exporter_yolo` (écart maximal 0). Les deux exports sont donc interchangeables.


**But** : localiser sur chaque page de garde de mémoire 4 zones (`titre`, `auteurs`, `encadrants`, `annee`) avec YOLOv8n, ou un repli documenté, et atteindre **mAP@0,5 ≥ 0,40** sur le jeu scellé (objectif O3).
**Reçoit** de 1.1 : `annotations.json` + `splits/`. **Fournit** à 1.4 et 2.3 : poids, boîtes (`predictions.json`), mAP, `docs/1_3_detection/repli_detection.md`.
**Équipe** : TCHAKOENG DANDE S. F., TCHATCHOUANG DJUICHI A., DILANGUE F. A. R., DJONTU MOAFO G.-R. ; renfort de 1.2 dès le jeudi.

## Calendrier (cahier des charges v5.0)

| Jour | Ce que 1.3 doit avoir fait |
|---|---|
| **Lun. 14** | Lire §6.6, §7.5, §8 ; installer l'environnement ; chaîne testée sur pages factices (`make_toy_dataset.py`) ; guide d'annotation relu avec 1.1 |
| **Mar. 15** | Participer à l'annotation et à la prise de vue ; premier entraînement sur les pages **synthétiques** de 1.1 |
| **Mer. 16** | ≥ 100 pages annotées le soir, puis conversion YOLO, entraînement (tâche T11 démarre l'après-midi) ; étiquette v0.1 |
| **Jeu. 17, 12 h** | **Porte G3** : mAP@0,5 val. Si < 0,20 : repli. Poids candidats publiés, seuils par classe réglés |
| **Ven. 18** | Annotations complètes, puis réentraînement final ; poids publiés (v0.5) ; branchement dans `memoires_modele.detecter()` |
| **Sam. 19** | Évaluation unique sur le jeu scellé par 3.4 ; audit des erreurs |
| **Dim. 20, 20 h** | Fiche modèle, poids finaux, `weights.lock.json`, v1.0 |

## Arborescence dans le dépôt MNEMIA

```
ai-service/axe1/sous_axe_1_3_detection/yolo/
  configs/yolo.yaml              réglages imposés (§7.5)
  common.py                      classes, lecture du contrat, conversions de boîtes
  detecteur.py                   lecture robuste PDF/images + détection (1 boîte par classe)
  predict.py                     lot de PDF/images -> predictions.json + rapport d'erreurs
  contract_to_yolo.py            annotations.json + splits -> dataset YOLO + data.yaml
  train_yolo.py                  entraînement, copie des poids, SHA-256
  eval_map.py                    AP@0,5 par classe, mAP, réglage des seuils (max F1)
  pdf_to_pages.py                PDF -> PNG 200 dpi + tâches Label Studio
  ls_to_contract.py              export Label Studio -> annotations.json + splits
  make_toy_dataset.py            fausses pages pour tester sans attendre 1.1
  fallback/regression_zones.py   repli : gabarits k-moyennes + MobileNetV3 + ridge
  notebooks/colab_yolo.md        entraîner sur GPU Colab (données synthétiques uniquement)
  weights/ runs/                 ignorés par git (poids publiés en release avec leur SHA-256)
docs/1_3_detection/                  guide d'annotation, décision de repli (G3), fiche modèle
tests/test_detection.py, tests/test_predict.py
```

## Pas à pas

### 1. Installer

```bash
python -m venv .venv && source .venv/bin/activate     # Windows : .venv\Scripts\activate
pip install -r requirements.txt   # depuis ai-service/axe1
pytest -q tests/test_detection.py      # 25 tests, < 5 s
```

### 2. Vérifier la chaîne sur des pages factices (5 minutes, CPU)

```bash
cd ai-service/axe1/sous_axe_1_3_detection/yolo
python make_toy_dataset.py --out ../../_toy --n 60
python contract_to_yolo.py --annotations ../../_toy/annotations.json --splits-dir ../../_toy/splits \
       --images-dir ../../_toy/pages --out ../../_toy_yolo
python train_yolo.py --data ../../_toy_yolo/data.yaml --epochs 15 --imgsz 416 --batch 8 --device cpu
```

Attendu : environ 1 minute sur 4 cœurs CPU et une mAP50 proche de 1 (pages trop simples : ce n'est **pas** un résultat, seulement la preuve que tout tourne).

### 3. Préparer les PDF et annoter (avec 1.1)

Tout se fait **sur ta machine** : les PDF réels sont nominatifs (N2).

```bash
# a) Télécharger le dossier Drive (clic droit -> Télécharger), dézipper dans C:/memoires/brut
# b) PDF -> images 200 dpi (+ inventaire.csv + label_studio_tasks.json)
python pdf_to_pages.py --pdf-dir C:/memoires/brut --out C:/memoires/pages_200dpi --first-only   # si 1 PDF = 1 mémoire
python pdf_to_pages.py --pdf-dir C:/memoires/brut --out C:/memoires/pages_200dpi                # si 1 PDF = lot de pages de garde
# c) Label Studio avec accès aux fichiers locaux
set LABEL_STUDIO_LOCAL_FILES_SERVING_ENABLED=true          # Linux/macOS : export ...=true
set LABEL_STUDIO_LOCAL_FILES_DOCUMENT_ROOT=C:\memoires
label-studio start
#    Projet -> Labeling Setup (gabarit du guide) -> Import -> label_studio_tasks.json
# d) Après annotation : Export -> JSON, puis
python ls_to_contract.py --export export.json --out <annotations.json> --splits-dir <splits>
```

Règles de tracé : `docs/1_3_detection/guide_annotation_zones.md`. Les pages qui ne sont pas des pages de garde (sommaire, corps du texte) : ne rien tracer, `ls_to_contract.py` les ignore. Si 1.1 a déjà publié `export_to_contract.py` et les splits, utiliser les leurs (`--no-splits`).

### 4. Convertir les vraies annotations

```bash
python contract_to_yolo.py --annotations <annotations.json> \
       --splits-dir <splits> --images-dir <pages_200dpi> --out <data_yolo> [--copy]
```

Lire les avertissements : image introuvable, plusieurs boîtes d'une même classe, taille d'image différente de l'annotation. `--copy` sous Windows (pas de liens symboliques).

### 5. Entraîner et mesurer

```bash
python train_yolo.py --data <data_yolo>/data.yaml              # réglages de configs/yolo.yaml
python predict.py --weights weights/detecteur_yolov8n.pt --images-dir <pages> \
       --split <splits>/val.json --out predictions/detection_val.json
python eval_map.py --annotations <annotations.json> \
       --predictions predictions/detection_val.json --split <splits>/val.json \
       --tune configs/seuils_detecteur.json
```

- La mAP se mesure **sans** seuils (scores bas nécessaires à la courbe). Les seuils servent au pipeline : `predict.py --thresholds configs/seuils_detecteur.json`.
- Si l'AP de `annee` est faible : relancer avec `--imgsz 800`.
- Coupure : `python train_yolo.py --data ... --resume runs/yolov8n_zones/weights/last.pt`.

### 5 bis. Prédire sur de vrais documents (PDF, images, photos)

```bash
python predict.py --weights weights/detecteur_yolov8n.pt --inputs /chemin/docs --out predictions/predictions.json
python predict.py ... --thresholds configs/seuils_detecteur.json --auto-rotate   # pipeline, photos tournées
```

- Entrées acceptées : PDF (page 1 rendue à 200 dpi, `--page N` sinon), PNG, JPEG, TIFF (multipage), BMP, WebP. Orientation EXIF des photos appliquée ; images en niveaux de gris, palette, transparence ou 16 bits converties en RGB.
- Un document illisible (vide, corrompu, PDF chiffré, page blanche, image trop petite, page inexistante) **n'arrête pas le lot** : il est absent de `predictions.json` et listé avec la raison dans `predictions.rapport.json`, avec les classes absentes et les temps par page. `--strict` renvoie le code 1 s'il y a au moins une erreur ; un modèle inutilisable renvoie le code 2.
- En bibliothèque : `from detecteur import Detecteur, charger_page` (voir l'en-tête de `detecteur.py`). C'est ce que `memoires_modele.detecter()` appellera.

### 6. Repli (seulement si mAP val < 0,20 jeudi midi)

```bash
python fallback/regression_zones.py train --annotations <A> --split-train <splits>/train.json --images-dir <pages> --out weights/repli.pkl
# train écrit aussi weights/repli.pkl.sha256 ; predict refuse un modèle sans cette empreinte ou modifié.
python fallback/regression_zones.py predict --model weights/repli.pkl --images-dir <pages> --split <splits>/val.json --out predictions/repli_val.json
python eval_map.py --annotations <A> --predictions predictions/repli_val.json --split <splits>/val.json
```

Puis remplir `docs/1_3_detection/repli_detection.md`.

## Règles à ne pas oublier

- **Pages réelles = niveau N2** : jamais sur GitHub, ni sur Colab ou Kaggle sans accord écrit du département. Entraîner sur les vraies pages **en local** (CPU possible : YOLOv8n sur ~140 pages à 640 px prend de l'ordre d'une heure). Colab et Kaggle : données synthétiques uniquement.
- Le jeu **test** n'est jamais converti ni regardé : il est ouvert une seule fois par 3.4 le 19 décembre.
- La mAP **officielle** est celle de `metrics.py` (3.4) sur `predictions.json`. `eval_map.py` sert à travailler : il calcule l'AP comme Ultralytics (101 points ; 0,995 au maximum).
- Ne pas changer l'ordre des classes après le premier entraînement.
- Branches `feat/1.3-…`, petits commits `feat: …`, revue par un autre sous-axe. Code sous AGPL-3.0 (Ultralytics).
