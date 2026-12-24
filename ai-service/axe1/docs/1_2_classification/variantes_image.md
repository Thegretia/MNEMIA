# Variantes de prétraitement et d'augmentation de la branche image

Tâche J2 (17/12/2026) de TCHATCHOUANG Aelle, reprise le 18/12/2026. Code : `sous_axe_1_2_classification/variantes_image.py`, tests : `tests/test_variantes_image.py` (4). Résultat : `resultats/1_2_classification/variantes_image.json`.

## Protocole

Toutes les variantes gardent ce qui suit :

- le réseau de la chaîne : MobileNetV3-Small entraîné depuis zéro, une sortie ;
- les mêmes vignettes de couverture : 192 × 136, niveaux de gris ;
- les mêmes cinq plis groupés du développement (490 documents) ;
- la graine 11, des lots de 32 et AdamW au taux de 0,002.

Seul change le prétraitement, l'augmentation ou la durée d'entraînement. La mesure est l'AUC sur le pli laissé de côté. Chaque variante est comparée à la référence par le test t corrigé de Nadeau et Bengio (5 plis). La régression logistique sur pixels (`pixels_lr`) sert de repère.

Le calcul a tourné dans l'espace de travail de Claude (2 cœurs, CPU) : de 1 à 2,5 minutes par pli et par variante.

## Résultats du 18/12

| Variante | Époques | AUC moyenne | IC 95 % | Écart à la référence | p |
|---|---|---|---|---|---|
| Référence (réglage de la chaîne) | 14 | 0,536 | 0,434 à 0,637 | sans objet | sans objet |
| 40 époques | 40 | 0,644 | 0,552 à 0,736 | +0,109 | 0,34 |
| Binarisation d'Otsu | 40 | 0,692 | 0,604 à 0,780 | +0,157 | 0,08 |
| Augmentation (décalage ± 4 px, contraste et luminosité ± 15 %, bruit) | 40 | 0,723 | 0,555 à 0,891 | +0,188 | 0,054 |
| Standardisation par image (moyenne 0, écart-type 1) | 40 | 0,729 | 0,678 à 0,781 | +0,194 | 0,047 |
| **Standardisation + augmentation** | 40 | **0,851** | 0,785 à 0,917 | **+0,315** | **0,015** |
| Repère : régression logistique sur pixels | sans objet | 0,855 | 0,817 à 0,894 | | |

AUC par pli de la meilleure variante : 0,849, 0,872, 0,910, 0,766 et 0,858.

## Lecture

- Le réglage actuel de la chaîne est **sous-entraîné et mal conditionné**. Allonger l'entraînement seul ne suffit pas (+0,11, non significatif).
- La standardisation par image est la plus stable (écart-type entre plis de 0,04). Elle retire les écarts de luminosité et de contraste entre numériques et scans, qui ne disent rien du label. L'augmentation aide autant en moyenne, mais elle est plus variable d'un pli à l'autre.
- **Combinées, elles portent MobileNetV3 au niveau de la ligne de base sur pixels** : 0,851 contre 0,855, sans différence mesurable (écart −0,005, p = 0,93). Le gain sur la référence est significatif (p = 0,015).
- Sur ce corpus, aucune variante entraînée depuis zéro ne dépasse la ligne de base. La variante « extracteur ImageNet gelé » est prête dans le code (`--poids-imagenet <fichier>`), mais les poids torchvision ne se téléchargent pas depuis l'espace de travail de Claude : elle reste à lancer sur Colab ou sur un PC qui a ces poids.

## Relance complète du 18/12 après-midi (`experiences.py`, modèle `mobilenetv3_std_aug`)

| Protocole | AUC |
|---|---|
| Validation croisée, 5 plis × 3 graines | 0,867 (précision moyenne 0,862) |
| Découpage temporel (entraînement avant 2021, validation après) | 0,825 |
| Courbe d'apprentissage, 25 % puis 50 % de l'entraînement | 0,500 puis 0,508 |

Contre la ligne de base sur pixels (15 paires) : +0,012, p = 0,62 ; contre l'ancien réglage : +0,28. La règle de choix de `analyse.py`, qui exige un gain significatif sur la ligne de base, retient donc toujours `pixels_lr` pour la paire « règle ». La paire du plan utilise `mobilenetv3_std_aug`. Il faut tout l'entraînement : avec 25 % ou 50 % des données, le réseau reste au niveau du hasard en 40 époques. Temps : 244 s d'entraînement par pli sur 2 cœurs, 2,7 ms d'inférence par document.

## Concordance avec la PR #55 (TCHATCHOUANG)

La comparaison d'Aelle (`augmentation_aelle.md`) porte sur une autre configuration : MobileNetV3-Large au **backbone ImageNet gelé**, en 224 × 224, sur un seul pli (98 documents de validation), graine 42 et 12 époques. Ses trois variantes ont des AUC proches (0,711 pour le redimensionnement seul, 0,721 avec rotation, luminosité et contraste, 0,698 pour l'augmentation de la branche de NOUMEDEM). Elle conclut qu'aucun gain de l'augmentation n'est établi, et que l'entraînement n'est pas terminé à 12 époques.

Les deux études concordent :

- les extracteurs entraînés tels quels plafonnent autour de 0,7 ;
- une augmentation photométrique légère ne suffit pas seule ;
- le gain décisif vient ici de la **standardisation par image combinée à l'augmentation**, sur 40 époques.

Ses remarques sont reprises : la règle de sélection du checkpoint (précision ≥ 0,7) n'est jamais satisfaite et retient l'époque 1, qui classe presque tout en « mémoire » ; `requirements-colab.txt` manquait de dépendances.

## Variante retenue et suite

Variante retenue pour la branche image : **standardisation + augmentation, 40 époques**. Les trois étapes ci-dessous sont faites depuis le 18/12 après-midi (`ModeleMobileNetStandardiseAugmente`, modèle `mobilenetv3_std_aug`) ; résultats dans `fusion_calibree.md` et `rapport_classification.md`. La chaîne figée (registre, v0.5.0) reste à mettre à jour lors du prochain gel de version.

1. intégrer la standardisation et l'augmentation dans `ModeleMobileNet` (`modeles.py`) ;
2. relancer `experiences.py` pour MobileNetV3 (5 plis × 3 graines), afin d'obtenir des probabilités hors pli comparables à celles du GRU ;
3. relancer `fusion.py`. Une branche image à 0,85 d'AUC ne changera sans doute pas le poids de la fusion, puisque le texte est parfait, mais elle rend le repli « image seule » utilisable quand le texte manque.
