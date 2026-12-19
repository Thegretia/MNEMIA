# Fusion calibrée MobileNetV3 + GRU et choix du seuil

Tâche J2 (17/12/2026) d'EVENGUE Philomène, reprise le 18/12/2026. Code : `sous_axe_1_2_classification/fusion.py` ; décision à l'inférence : `inference_classification.decider` ; tests : `tests/test_fusion.py` (6). Résultat : `resultats/1_2_classification/fusion_calibree.json`.

## Méthode

Tout se passe sur le développement (490 documents, 5 plis). Le test scellé n'est pas lu.

1. **Calibration** de chaque branche par régression de Platt, `p = sigmoïde(a · logit(score) + b)`. Elle est ajustée hors pli : les scores du pli k sont calibrés par un calibrateur appris sur les quatre autres plis. Les scores d'entrée sont les probabilités hors pli de `experiences.py`, moyennées sur les graines 11, 22 et 33.
2. **Fusion** : `p = w · p_image + (1 − w) · p_texte`, w pris sur une grille de pas 0,05. Le critère est la **perte logarithmique**, pas l'AUC : le GRU a une AUC de 1,0 sur ce corpus, si bien que l'AUC ne départage aucun poids. À égalité, le poids le plus faible de l'image l'emporte.
3. **Seuil** : précision maximale parmi les seuils qui atteignent le rappel de réglage de 0,90. Ce réglage laisse une marge au-dessus de l'objectif O1 (rappel ≥ 0,85). Le seuil est choisi pour la fusion, pour l'image seule (texte illisible) et pour le texte seul (rendu d'image impossible). Ces trois seuils alimentent `ParametresDecision`.
4. **Mesure honnête** : poids et seuil appris sur quatre plis, appliqués au cinquième (`imbrique` dans le JSON).

## Résultat du 18/12

| | AUC | Perte log. | ECE |
|---|---|---|---|
| MobileNetV3, brut | 0,517 | 0,744 | 0,149 |
| MobileNetV3, calibré | 0,501 | 0,690 | 0,002 |
| GRU, brut | 1,000 | 0,00065 | 0,0007 |
| GRU, calibré | 1,000 | 0,00001 | 0,00001 |

- **Poids de l'image retenu : 0,0**, sur tout le développement et dans chacun des cinq plis. La perte logarithmique croît de façon monotone avec w (0,05 donne 0,025 ; 0,5 donne 0,286 ; 1,0 donne 0,690).
- Seuils : fusion 0,5001, texte seul 0,5001, image seule 0,4589.
- Hors pli imbriqué, au seuil : rappel 1,000, précision 1,000 (226 VP, 0 FP, 0 FN, 264 VN).

## Lecture

La fusion est en place et testée : sur un jeu simulé où chaque branche apporte une part de l'information, elle choisit un poids intermédiaire et fait mieux que chaque branche seule (`test_fusion_utile_quand_les_branches_se_completent`). Sur le corpus synthétique, elle rend un poids nul pour l'image. Ce n'est pas un défaut de la fusion : **le MobileNetV3 entraîné depuis zéro ne fait pas mieux que le hasard** (AUC 0,50 à 0,52 selon la graine), alors que la régression logistique sur pixels atteint 0,856 en validation croisée. L'image contient donc un signal, que ce réseau n'exploite pas. La comparaison des variantes d'image (tâche de TCHATCHOUANG, `docs/1_2_classification/variantes_image.md`) cherche une branche image utile. Tant qu'il n'y en a pas :

- la décision repose sur le texte ;
- le repli « image seule » ne vaut guère mieux qu'un tirage : précision 0,47 au seuil. Un document sans texte lisible doit donc partir en vérification humaine plutôt qu'être classé sur l'image.

## Mise à jour du 18/12 après-midi : branche image retenue

La branche image du plan est désormais `mobilenetv3_std_aug` : vignettes standardisées, augmentation, 40 époques (`configs/axe1.yaml`, `variantes_image.md`). Elle a été relancée sur 5 plis × 3 graines, puis la fusion a été recalculée.

| | AUC | Perte log. | ECE |
|---|---|---|---|
| MobileNetV3 retenu, brut | 0,863 | 0,551 | 0,127 |
| MobileNetV3 retenu, calibré | 0,846 | 0,475 | 0,048 |

AUC par graine : 0,792, 0,841 et 0,865 (l'ancien réglage était à 0,51-0,52).

- **Poids de l'image toujours nul** : la perte logarithmique croît encore avec w (0,016 à w = 0,05, 0,475 à w = 1). Le texte reste parfait sur ce corpus.
- **Le repli « image seule » devient utilisable.** Hors pli, avec un seuil appris sur les autres plis, il obtient un rappel de 0,894, au-dessus de l'objectif O1 de 0,85, pour une précision de 0,618 (202 VP, 125 FP, 24 FN, 139 VN). Le seuil d'image seule est maintenant de 0,2600. Ce repli continue d'envoyer le document en vérification humaine, car un document sur trois qu'il classe « mémoire » est un « autre ».

