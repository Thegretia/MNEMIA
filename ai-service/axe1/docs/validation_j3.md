# État des tâches du jour 3 (18/12/2026, sous-axe 1.3 : détection des quatre zones)

État au 18/12/2026, 13 h 30, après la fusion de la branche `axe1/j3-cloture` (branches de NGETCHOU et d'Aelle, variante image retenue). Référence : l'audit du 17/12 à 23 h 30.

| # | Personne | Tâche J3 | État | Preuve ou reste à faire |
|---|---|---|---|---|
| 1 | HALIMATOU Sadiya | Intégrité des images, doc_id et chemins du dataset de détection | À faire | Vérifier `detection/yolo_dataset` (images, labels, noms) contre `documents.json` |
| 2 | MENEHENOUE Cyrielle | Dimensions des pages, cohérence images/labels YOLO | Partiel | Dimensions des 490 couvertures contrôlées (`audit_images_entree.csv`) ; cohérence avec les labels YOLO à vérifier |
| 3 | KWARISSA LADA Lydia | Géométrie des boîtes (débordements, boîtes vides, cadrage) | À faire | `regles_boites.py` fournit les règles ; rapport à produire sur `annotations.json` |
| 4 | TSAGUE TIP Nydhelle | Labels de classes, correspondance sémantique des zones | Couvert par d'autres | `tests/test_regles_boites.py` (concordance des fichiers de classes), correspondance zones/champs de DONTSAGUE |
| 5 | DASSI Riostelle | Absence de fuite entre splits de détection, configuration figée | Assignée (téléphone) | Tâche 2 de sa liste du 18/12 ; contrôle anti-fuite général déjà VALIDE |
| 6 | KONO TCHOUMBA Jordan | Revue croisée d'annotations, arbitrage | Partiel | Double annotation de LOT01 à terminer |
| 7 | NOUMEDEM MEGNIKENG Nerge | Prétraitement image pour YOLOv8n | À faire | aucune |
| 8 | KPOUMIE Amza | Listes de fichiers et YAML du dataset | Anticipé (DJONTU, KONO) | `data.yaml` et listes existants, à valider par KPOUMIE |
| 9 | EVENGUE Philomène | Métriques par classe, seuils de confiance | Anticipé (LINAMOU) | AP50 par classe dans `comparaison_detecteurs.json` |
| 10 | NGETCHOU Ivana | Environnement YOLO reproductible | **Fait** | `yolo/entrainement_reproductible.py`, `environnement_yolo.md`, 5 tests ; commits sous l'identité Git de LINAMOU |
| 11 | TCHAKOENG DANDE Sosthène | Mapping des quatre classes, validation des annotations YOLO | Partiel | Classes unifiées et testées ; LOT01 contrôlé sur le format seulement |
| 12 | TCHATCHOUANG Aelle | Entraînement YOLOv8n, export du meilleur checkpoint | Anticipé (LINAMOU, DJONTU) | 3 graines, mAP@0,5 0,999 ; poids hors dépôt |
| 13 | DILANGUE Franck | QA des boîtes, mAP@0,5 global et par classe | Anticipé, validé | O2 atteint en validation |
| 14 | DJONTU MOAFO Géraud-René | Post-traitement des boîtes et repli | Anticipé, validé | `detecteur.py`, repli par régression de zones |
| 15 | FOUODJI TAKO Prudencia | Crops des zones sur les champs natifs | À faire | aucune |
| 16 | LINAMOU Guy Aristide | Lisibilité des crops | Anticipé, validé | `lisibilite_crops.json` |
| 17 | MATOUKAM CHOMSEM Mary | Galerie des faux positifs et négatifs par zone | À faire | aucune |
| 18 | DONTSAGUE AYMLE Miguel | Correspondance classes de zones / champs | **Fait** | PR #52 fusionnée, 12 tests |
| 19 | BEBEY DOUALA Loic | predictions.json de détection | À faire | `verifier_predictions.py` ne couvre que la classification |

Bilan : 2 faites, 3 anticipées et validées, 3 anticipées à valider, 4 partielles (dont une couverte par d'autres), 1 assignée, 6 à faire.

## Travaux du 18/12 qui avancent les jours suivants

- Branche image de la classification : la variante retenue (`mobilenetv3_std_aug`) atteint une AUC de 0,867 en validation croisée. Le repli « image seule » passe le rappel O1 hors pli (0,894). Elle reste à figer dans le registre au prochain gel de version (J4).
- Benchmark OCR reproductible (`sous_axe_1_4_extraction/benchmark_ocr.py`, branche de NGETCHOU) : prêt pour le J4, aucune mesure produite.
- Recette (J4 et J5) : l'archive scellée d'origine (`055aa314…`) n'est ni sur le PC du responsable ni sur son Drive. Décision en attente : la retrouver chez LINAMOU, ou resceller. Décision prise le 19 décembre : rescellement, voir D13 du journal.
