# Décision d'outil d'annotation : CVAT vs LabelImg
Règle du plan Axe 1 : retenir **CVAT** si son export YOLO est vérifié dès le 16/12/2026 ; sinon basculer sur **LabelImg** avec lots fixes.

## Comparatif appliqué sur la couverture test (`M017_p01.jpg`)

| Critère | CVAT | LabelImg | Observation sur `M017_p01.jpg` |
| :--- | :--- | :--- | :--- |
| **Travail collaboratif (1.1 + 1.3)** | Web, répartition des tâches/lots et double vérification centralisée | Local, échange manuel de dossiers d'images et fichiers `.txt` | Adapté au suivi des lots et au contrôle croisé >= 10 % |
| **Export YOLO** | Natif (*YOLO 1.1* / *Ultralytics*), vérifié avec `classes.txt` | Natif (`.txt` normalisé `classe xc yc w h` + `classes.txt`) | Ordre des 4 classes (`0..3`) et coordonnées `[0, 1]` validés |
| **Précision géométrique** | Zoom fin, ajustement précis des boîtes sans débordement | Rapide pour tracer des rectangles sur poste fixe | Permet d'englober les 2 blocs grisés d'encadrants sans mordre sur le cadre |
| **Confidentialité & disponibilité** | Instance privée / locale autorisée uniquement ; dépend du réseau | 100 % hors connexion sur poste local | LabelImg conservé comme repli immédiat en cas de coupure réseau |

## Protocole de vérification (15 min)
1. Importer une couverture test autorisée (ex. `M017_p01.jpg`) dans CVAT avec l'ordre exact de `config/classes.txt`.
2. Tracer les zones (`theme`, `auteurs`, `encadrants`, `annee`) selon `docs/guide_annotation.md` et exporter au format YOLO.
3. Contrôler la conformité et l'IoU (>= 0,80) avec `python scripts/controle.py <dossier_export> <dossier_reference>`.

## Arbitrage retenu (16/12/2026)
- **Outil principal retenu :** **CVAT** (instance privée autorisée, export YOLO validé).
- **Outil de repli :** **LabelImg** (lots fixes en local si indisponibilité réseau ou serveur CVAT).
- **Validé par :** KONO TCHOUMBA Jordan Julien Claude (1.1) — en coordination avec le sous-axe 1.3 — **le :** 16/12/2026

17/12 : LOT01 annoté et exporté avec CVAT, 0 erreur de format.
