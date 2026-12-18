# Rapport de classification hors pli

Tâche J2 (17/12/2026) de DILANGUE Franck, reprise le 18/12/2026. Code : `sous_axe_1_2_classification/rapport_classification.py` ; tests : `tests/test_rapport_classification.py` (2). Résultat complet, avec la liste des documents mal classés : `resultats/1_2_classification/rapport_classification.json`.

## Protocole

490 documents du développement (226 mémoires, 264 autres), 5 plis groupés par doublons. Chaque document est classé par un poids et un seuil appris sur les quatre autres plis, au rappel de réglage de 0,90. Les scores sont les probabilités hors pli de MobileNetV3 et du GRU, moyennées sur trois graines puis calibrées (`fusion.py`). Le test scellé n'est pas utilisé.

## Résultats du 18/12

| Configuration | Rappel | Précision | F1 | Exactitude | VP | FP | FN | VN |
|---|---|---|---|---|---|---|---|---|
| Fusion (poids de l'image 0 dans chaque pli) | 1,000 | 1,000 | 1,000 | 1,000 | 226 | 0 | 0 | 264 |
| Texte seul (GRU) | 1,000 | 1,000 | 1,000 | 1,000 | 226 | 0 | 0 | 264 |
| Image seule (MobileNetV3) | 0,796 | 0,459 | 0,583 | 0,473 | 180 | 212 | 46 | 52 |

Matrice de confusion de l'image seule (lignes : réel ; colonnes : prédit) :

| | prédit mémoire | prédit autre |
|---|---|---|
| mémoire | 180 | 46 |
| autre | 212 | 52 |

Par type de PDF, l'image seule donne : numérique, rappel 0,799 et précision 0,465 ; scan, rappel 0,793 et précision 0,451. La fusion et le texte seul ne font aucune erreur, ni sur les numériques (134 VP, 153 VN) ni sur les scans (92 VP, 111 VN).

AUC par graine : GRU 1,0 pour les graines 11, 22 et 33 ; MobileNetV3 0,514, 0,515 et 0,519.

## Analyse des erreurs

- **Fusion et texte : aucune erreur.** Sur ce corpus synthétique, la couverture d'un mémoire contient toujours les mots « mémoire » ou « en vue de l'obtention », et celle d'un document « autre » jamais. Le score parfait mesure donc un corpus facile, pas une performance attendue sur de vrais mémoires. L'objectif O1 (rappel ≥ 0,85) est atteint, mais il faudra le remesurer sur les vrais mémoires (protocole `donnees_reelles/`).
- **Image seule : 258 erreurs, dont 212 faux positifs.** Après calibration, toutes les probabilités de l'image tiennent entre 0,459 et 0,471 : le réseau ne sépare pas les classes, et le seuil appris classe presque tout en « mémoire ». Les scans ne sont pas plus touchés que les numériques. La cause tient au modèle, pas à l'image : la régression logistique sur pixels atteint une AUC de 0,856 en validation croisée.

## Conséquences

1. La décision repose sur le GRU. La branche image ne sert que de repli, et ce repli envoie désormais le document en vérification humaine (`integration_recette/pipeline.py`).
2. Priorité pour la branche image : obtenir un MobileNetV3 qui fasse au moins aussi bien que la ligne de base sur pixels (voir `variantes_image.md`).

## Mise à jour du 18/12 après-midi : branche image retenue (`mobilenetv3_std_aug`)

Rapport régénéré avec la branche image retenue. La fusion et le texte seul restent sans erreur. L'image seule devient :

| Configuration | Rappel | Précision | F1 | Exactitude | VP | FP | FN | VN |
|---|---|---|---|---|---|---|---|---|
| Image seule, réglage d'origine (ci-dessus) | 0,796 | 0,459 | 0,583 | 0,473 | 180 | 212 | 46 | 52 |
| **Image seule, variante retenue** | **0,894** | **0,618** | 0,731 | 0,696 | 202 | 125 | 24 | 139 |

Par type de PDF : numériques, rappel 0,910 et précision 0,595 ; scans, rappel 0,870 et précision 0,656. Le repli « image seule » passe donc l'objectif O1 de rappel hors pli. Sa précision limite toujours son usage à un tri avant vérification humaine.

