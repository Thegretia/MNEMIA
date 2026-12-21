# Test des crops sur les champs natifs

Tâche J3 de FOUODJI TAKO Prudencia (PR #72). Rapport d'origine : `rapport_test_crops_natifs.pdf` (3 pages fictives, 60 cas). Code : `sous_axe_1_4_extraction/tester_crops_natifs.py`. Tests : `tests/test_crops_natifs.py` (4).

Question : si la boîte du détecteur est imparfaite, le texte natif lu dans cette boîte est-il encore le bon champ ?

| Entrée | Sortie |
|---|---|
| 27 mémoires numériques du pli de validation (`charger_corpus`), boîtes vraies ou `predictions_validation_<détecteur>.json` | `resultats/1_4_extraction/crops_natifs.json` : verdicts par zone, effectifs seulement |

## Résultats du 21 décembre 2026 (108 zones, fonction `extraire_natif` de la chaîne)

| Boîtes | ok | tronqué | trop large | vide | faux |
|---|---|---|---|---|---|
| parfaites | 108 | 0 | 0 | 0 | 0 |
| décalées de 1 % en largeur et 0,4 % en hauteur | 108 | 0 | 0 | 0 | 0 |
| trop serrées (30 % de chaque côté) | 0 | 37 | 1 | 28 | 42 |
| trop larges (9 % de la page en haut et en bas) | 46 | 0 | 62 | 0 | 0 |
| non détectées | 0 | 0 | 0 | 108 | 0 |
| détecteur heuristique | 106 | 1 | 0 | 0 | 1 |
| YOLOv8n, graine 11 | 107 | 0 | 0 | 0 | 1 |

Les conclusions du rapport d'origine tiennent sur le corpus de la chaîne : un léger décalage est sans effet, une boîte trop serrée est le risque principal, une zone non détectée laisse le champ vide. La marge automatique que le rapport demandait existe déjà (`marge` 0,005 de la hauteur de page).

Point à retenir : les fichiers `predictions_validation_yolov8n_*.json` contiennent aussi les boîtes de très faible confiance. Lus sans le filtre `meilleure_par_classe` du pipeline, ils font tomber l'exactitude de 0,991 à 0,463 : tout module qui les relit doit appliquer ce filtre.

## Intégration

Le script d'origine fabriquait trois PDF avec PyMuPDF et un découpage propre ; il passe maintenant par `extraire_natif`, sur les documents `MNM-` et les boîtes réelles du détecteur, comme le rapport le demandait en « prochaine étape ». Les 45 images et les 3 PDF générés ne sont pas versionnés.
