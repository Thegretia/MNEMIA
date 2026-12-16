# CVAT ou LabelImg
Règle du plan : CVAT si son export YOLO est vérifié le 16/12, sinon LabelImg avec lots fixes.

| Critère | CVAT | LabelImg |
|---|---|---|
| Usage | Web, tâches assignables à plusieurs | Local, hors connexion |
| Confidentialité | Instance locale ou accès privé autorisé seulement | Fichiers sur le poste |

Test (15 min) : importer M017_p01.jpg, créer les classes dans l'ordre de classes.txt, dessiner les boîtes,
exporter en YOLO, puis lancer `python scripts/controle.py <export> <reference>` (IoU attendu >= 0,8 par boîte).

Décision : [ ] CVAT  [ ] LabelImg — testé par : ______ le : ______
