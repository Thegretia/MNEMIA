# Livrables des jours 1 à 4 de NOUMEDEM MEGNIKENG Nerge

Sources : archive `NOUMEDEM_Axe1_Jours1-4.zip` et trois branches dont les PR (#63, #65, #66) avaient été fermées sans fusion. Ce document dit où chaque livrable se trouve dans la chaîne.

| Jour | Tâche | Où, dans la chaîne | État |
|---|---|---|---|
| J1 | couvertures normalisées et cohérence visuelle | contrôles portés dans `sous_axe_1_1_corpus/controles/coherence_couvertures.py` | mesuré : 490 couvertures, 0 anomalie |
| J2 | MobileNetV3, poids et `score_cnn` | `sous_axe_1_2_classification/branche_image_mobilenetv3.py` et notebook `1_2_noumedem_entrainement_mnm.ipynb`, plus complets que le script de l'archive ; version publiée : v1.0.0 (transfert ImageNet) | fait, AUC 0,890 (D16) |
| J3 | variantes de prétraitement pour YOLOv8n | `sous_axe_1_3_detection/pretraitement_yolo.py` (PR #63), qui couvre les cinq variantes de l'archive sauf le débruitage avec accentuation | code et 27 tests faits, comparaison d'entraînements non mesurée |
| J4 | découpe des zones et prétraitement OCR | `docs/1_4_extraction/crops_et_pretraitement_ocr.md` (PR #66) ; contrôle de l'encre et texte clair sur fond sombre dans `sous_axe_1_4_extraction/qualite_crops.py` | fait |

Ce qui n'a pas été repris de l'archive, et pourquoi :

- le redimensionnement des couvertures en 794 x 1123 et les pages `DOC0000` : la chaîne travaille sur des pages rendues à 150 dpi, identifiées `MNM-` ;
- `entrainer_mobilenetv3.py` : même modèle, mais sans validation croisée ni arrêt sur l'AUC ; la version de l'auteur dans la chaîne le remplace ;
- la binarisation d'Otsu avant l'OCR : elle est mesurée moins bonne que `fond` (CER moyen 0,247 contre 0,016, `pretraitement_decision.json`).

Couvertures visuellement proches : 137 des 490 couvertures partagent leur empreinte 8 x 8 avec une autre (52 groupes). Ce n'est pas un doublon : l'empreinte ne voit que la mise en page, que le générateur réutilise. C'est la raison pour laquelle D1 compare le texte et non l'image.
