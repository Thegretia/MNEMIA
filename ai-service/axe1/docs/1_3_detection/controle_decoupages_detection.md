# Contrôle des découpages de détection

Tâche J3 de DASSI Riostelle (18 décembre 2026). Outil : `sous_axe_1_3_detection/controle_decoupages_detection.py`. Tests : `tests/test_controle_decoupages_detection.py` (15).

Le jeu de détection est dérivé de `decoupage.json` : seules les couvertures de la classe mémoire du développement sont exportées, le pli 0 forme la partie `val`, les quatre autres plis la partie `train`. Ce contrôle vérifie que l'export obtenu respecte cette règle et le fige, pour qu'un entraînement de YOLOv8n ou un réglage du repli ne puisse pas se faire sur un jeu qui a changé en cours de route.

## Commandes

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
# contrôle seul
python -m sous_axe_1_3_detection.controle_decoupages_detection --yolo <dossier du jeu YOLO> --sortie resultats/1_3_detection/controle_decoupages_detection.json
# contrôle puis gel de la configuration, si le verdict est VALIDE
python -m sous_axe_1_3_detection.controle_decoupages_detection --yolo <dossier du jeu YOLO> --figer
# avant chaque entraînement : comparaison à la configuration figée
python -m sous_axe_1_3_detection.controle_decoupages_detection --yolo <dossier du jeu YOLO> --verifier-figee
```

Sans `--yolo`, le dossier est celui de la clé `chemins.yolo` de `configs/axe1.yaml`. Le code de sortie est 0 sans erreur, 1 sinon. L'archive du test n'est jamais ouverte : les identifiants du test sont déduits de `doublons.json` moins le développement, comme dans le contrôle anti-fuite de la tâche J2.

## Ce qui est vérifié

| Niveau | Contrôle |
|---|---|
| Parties | `train` et `val` disjointes ; aucun document du test ; aucun document hors du développement |
| Découpage | `val` égale aux mémoires du pli de validation, `train` égale aux mémoires de l'entraînement ; un mémoire du découpage sans image exportée est une erreur |
| Doublons | aucun groupe de doublons réparti entre `train` et `val` |
| Fonds | les images `bg_*` (documents « autre » sans boîte) sont admises en `train` seulement et ne portent l'identifiant d'aucun document du test ou de la validation |
| Étiquettes | une étiquette par image et inversement ; cinq champs par ligne, classe de 0 à 3, coordonnées dans [0 ; 1], largeur et hauteur positives ; une boîte au plus par classe |
| Annotations | chaque étiquette égale, à 0,002 près, la conversion de la boîte de `annotations.json` |
| data.yaml | classes dans l'ordre du contrat (THEME, AUTEURS, ENCADRANTS, ANNEE), parties `images/train` et `images/val`, aucune partie `test` |

## Configuration figée

`--figer` écrit `resultats/1_3_detection/configuration_detection_figee.json` : pli de validation, graine du découpage, classes, hyperparamètres d'entraînement lus dans `configs/axe1.yaml` (taille d'image, époques, graines, seuil d'IoU), empreinte de `data.yaml` sans son chemin absolu, et, pour chaque partie, l'effectif, le nombre de fonds et les SHA-256 de la liste des identifiants et du contenu des étiquettes. Le fichier ne contient aucun identifiant, seulement des empreintes. `--verifier-figee` signale chaque écart par son nom.

## État au 18 décembre 2026

Le contrôle est validé par 15 tests, dont un qui passe par `exporter_yolo` du dépôt (liens symboliques, `data.yaml` réel). Il n'a pas encore été exécuté sur l'export du corpus complet : cette exécution demande le dossier de données de l'axe et produit `configuration_detection_figee.json`. Tant que ce fichier n'est pas commité, la tâche n'est pas close.

Limites : l'export produit par `contract_to_yolo.py` (annotations au format Label Studio) est contrôlé pour les parties, les doublons, les étiquettes et `data.yaml`, mais la comparaison aux coordonnées de `annotations.json` suppose le format du contrat de l'axe (`classe`, `x0`, `y0`, `x1`, `y1`).
