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
| data.yaml | classes dans l'ordre du contrat (THEME, AUTEURS, ENCADRANTS, ANNEE), comparées sous leur forme canonique (`THEME` et `titre` sont la classe 0), parties `images/train` et `images/val`, aucune partie `test` |

## Configuration figée

`--figer` écrit `resultats/1_3_detection/configuration_detection_figee.json` : pli de validation, graine du découpage, classes, hyperparamètres d'entraînement lus dans `configs/axe1.yaml` (taille d'image, époques, graines, seuil d'IoU), empreinte de `data.yaml` sans son chemin absolu, et, pour chaque partie, l'effectif, le nombre de fonds et les SHA-256 de la liste des identifiants et du contenu des étiquettes. Le fichier ne contient aucun identifiant, seulement des empreintes. `--verifier-figee` signale chaque écart par son nom.

## État au 18 décembre 2026

Le contrôle est validé par 16 tests, dont un qui passe par `exporter_yolo` du dépôt (liens symboliques, `data.yaml` réel).

Exécution sur le corpus synthétique complet (18/12, branche `axe1/1.1-dassi-reprise-j3-j5`) :

| Export contrôlé | Verdict | train | val | Étiquettes |
|---|---|---|---|---|
| `donnees_detection.exporter_yolo` (chaîne) | VALIDE | 181 | 45 | 226 |
| `yolo/contract_to_yolo.py --corpus` | VALIDE | 181 | 45 | 226 |

La configuration est figée dans `resultats/1_3_detection/configuration_detection_figee.json`. Les fichiers
d'entrée qui la déterminent (`annotations.json`, `decoupage.json`, `doublons.json`) ont la même empreinte sur le PC
du responsable et dans l'environnement de travail : le fichier figé vaut pour les deux. Avant chaque entraînement
de YOLOv8n ou réglage du repli : `--verifier-figee`.

Les deux exports écrivent les classes sous deux orthographes (`THEME` pour la chaîne, `titre` pour
`contract_to_yolo.py`) ; le contrôle les compare sous leur forme canonique, comme `tests/test_regles_boites.py`.
