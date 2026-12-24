# Comparaison des augmentations d'image (MNEMIA, sous-axe 1.2)

Auteure : TCHATCHOUANG DJUICHI Aelle (PR #55). Tableau : `resultats/1_2_classification/augmentation_aelle_comparatif.csv`. Comparaison complémentaire sur les cinq plis : `variantes_image.md`.

## Objet
Comparer trois augmentations appliquées à l'entraînement de la branche image MobileNetV3.

| Variante | Entraînement |
|---|---|
| A | redimensionnement 224 x 224 et normalisation |
| B | A + rotation de 4 degrés, luminosité et contraste 0,3 |
| C | augmentation actuelle de Nerge (B + flou et bruit) |

La validation reçoit le même traitement (redimensionnement et normalisation) pour les trois.

## Données et protocole
- Base : branche `axe1/restructuration`, commit `f1b69a6`.
- Corpus synthétique régénéré avec les scripts de l'équipe ; découpage `decoupage.json`.
- Train : 392 documents. Validation (pli 0) : 98 documents. Image : page 1.
- Identifiants `MNM-…` du corpus de l'équipe.
- Graine 42, 12 époques, lots de 16, taux 0,001, backbone gelé.
- `ib.make_transforms` est remplacée dans le notebook puis restaurée.
- Le test scellé n'est jamais chargé.

## Résultats sur la validation (seuil 0,5)
`vn`, `fp` : documents « autre » bien ou mal classés. `fn`, `vp` : mémoires manqués ou trouvés.

| variante | modele | epoque | rappel | precision | f1 | auc | vn | fp | fn | vp |
|---|---|---|---|---|---|---|---|---|---|---|
| A | regle_nerge | 1 | 1,0 | 0,517 | 0,682 | 0,667 | 11 | 42 | 0 | 45 |
| A | epoque_12 | 12 | 0,667 | 0,577 | 0,619 | 0,711 | 31 | 22 | 15 | 30 |
| B | regle_nerge | 1 | 0,978 | 0,53 | 0,688 | 0,681 | 14 | 39 | 1 | 44 |
| B | epoque_12 | 12 | 0,667 | 0,588 | 0,625 | 0,721 | 32 | 21 | 15 | 30 |
| C | regle_nerge | 1 | 0,978 | 0,506 | 0,667 | 0,661 | 10 | 43 | 1 | 44 |
| C | epoque_12 | 12 | 0,689 | 0,534 | 0,602 | 0,698 | 26 | 27 | 14 | 31 |

Durée moyenne d'une époque (cpu) : A : 36 s, B : 52 s, C : 77 s.

## Effet observé
- À la 12e époque, les écarts d'AUC entre variantes sont petits face à l'incertitude
  (environ ± 0,10, estimation approchée pour 98 documents).
  Aucun gain mesurable de l'augmentation n'est établi.
- Proposition : A, la plus simple et la plus rapide, à confirmer par l'équipe.

## Limites
- Une seule graine et un seul pli ; aucun test statistique.
- La règle de Nerge (précision >= 0,7) n'est jamais satisfaite : elle retient l'époque 1,
  qui classe presque tout en « mémoire ».
- La perte de validation baisse encore à l'époque 12 : entraînement probablement inachevé.
- Données synthétiques : rien n'est démontré sur de vrais mémoires.

## Reproduire
Exécuter `notebooks/1_2_augmentation_aelle.ipynb` du début à la fin (Google Colab, ou machine
Linux/Windows avec Git et Tesseract français). Dépendances : `requirements-colab.txt`
(ou `requirements.txt` hors Colab) de `ai-service/axe1`, plus `reportlab==5.1.3`.
Les poids et les données restent hors de Git.

Versions utilisées (Python 3.13.18) :
- torch : 2.14.1+cpu
- torchvision : 0.29.1+cpu
- pillow : 13.0.0
- numpy : 2.5.5
- pandas : 2.2.3

Travail réalisé avec l'aide d'un assistant d'IA (Claude).
