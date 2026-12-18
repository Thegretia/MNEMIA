# Environnement YOLO reproductible

Ce document décrit comment entraîner YOLOv8n pour la détection des zones, interrompre l'entraînement et le relancer, avec un environnement décrit et un journal écrit à chaque exécution. Le script est `sous_axe_1_3_detection/yolo/entrainement_reproductible.py`. Il complète `train_yolo.py`, qui reste utilisable.

## 1 Installation

Les versions exactes sont dans `requirements.txt` (torch 2.14.1, torchvision 0.29.2, ultralytics 8.4.239). Sur Colab, avec un GPU activé, torch est préinstallé : n'installer que Ultralytics à la version indiquée.

```
pip install ultralytics==8.4.239
```

## 2 Lancement

Depuis `ai-service/axe1`, une fois les données converties au format YOLO par `contract_to_yolo.py` (voir `colab_yolo.md`) :

```
python -m sous_axe_1_3_detection.yolo.entrainement_reproductible \
    --data <dossier_yolo>/data.yaml --project <dossier_des_executions> \
    --poids-sortie sous_axe_1_3_detection/yolo/weights/detecteur_yolov8n.pt
```

Les réglages viennent de `configs/yolo.yaml` ; `--imgsz`, `--epochs`, `--batch` et `--seed` les remplacent pour une exécution. Sans `--device`, le GPU est utilisé s'il existe, le CPU sinon. Si un GPU est demandé et absent, le script s'arrête au lieu de passer silencieusement sur le CPU, ce qui fausserait les durées consignées. Sur Colab, `--project` doit pointer vers le Drive.

## 3 Fichiers écrits

Tableau 1. Contenu du dossier d'exécution `<project>/<name>`.

| Fichier | Contenu |
|---|---|
| `environnement.json` | versions de Python, PyTorch, CUDA et Ultralytics, processeur, GPU, réglages, SHA-256 de la configuration et de `data.yaml` |
| `entrainement.log` | journal de ce script et d'Ultralytics, avec horodatage |
| `weights/last.pt` | état à la fin de chaque époque, utilisé pour la reprise |
| `weights/best.pt` | meilleur état selon le critère d'Ultralytics |
| `weights/epoch<N>.pt` | un point de contrôle par période `save_period` de la configuration |

Avec `--poids-sortie`, les meilleurs poids sont copiés à l'emplacement demandé et leur SHA-256 est écrit dans le journal. Les fichiers `.pt` ne vont pas dans Git : ils passent par une release, avec leur empreinte.

## 4 Reprise après une coupure

Relancer la même commande. Si `weights/last.pt` existe dans le dossier d'exécution, l'entraînement reprend à l'époque suivante avec les réglages d'origine. `--nouvel-entrainement` ignore ce fichier et repart de zéro dans le même dossier.

## 5 Reproductibilité

La configuration fixe la graine (42) et le mode déterministe d'Ultralytics. La reproductibilité exacte n'a pas été mesurée : elle se vérifie en lançant deux entraînements de même graine sur la même machine et en comparant les SHA-256 de `best.pt`. Une différence entre un GPU et un CPU, ou entre deux versions de CUDA, est possible et doit être signalée dans la fiche du modèle.

## 6 Essai de fumée

Avant le vrai entraînement, vérifier la chaîne sur de fausses pages :

```
python sous_axe_1_3_detection/yolo/make_toy_dataset.py --out /tmp/toy --n 60
python sous_axe_1_3_detection/yolo/contract_to_yolo.py --copy --annotations /tmp/toy/annotations.json \
    --splits-dir /tmp/toy/splits --images-dir /tmp/toy/pages --out /tmp/toy_yolo
python -m sous_axe_1_3_detection.yolo.entrainement_reproductible --data /tmp/toy_yolo/data.yaml \
    --project /tmp/runs --device cpu --epochs 2 --imgsz 320
```

Interrompre pendant la deuxième époque puis relancer la dernière commande doit produire une ligne de reprise dans le journal. Cet essai n'a pas été exécuté lors de la rédaction : Ultralytics n'était pas installé sur la machine de rédaction. Les tests du dépôt couvrent les fonctions de choix du périphérique, de recherche du point de reprise et de lecture des réglages, pas l'entraînement lui-même.

## 7 Licence

Ultralytics et les poids YOLOv8 sont sous licence AGPL-3.0, qui impose de publier le code d'un service les utilisant (voir `docs/licences.md`). La version v0.5.0 retient l'heuristique de mise en page, sous licence permissive, parce que YOLOv8n n'a pas fait significativement mieux. Cet environnement ne sert que si YOLOv8n est promu après une nouvelle comparaison.
