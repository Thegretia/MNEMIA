# Reprise des tâches du jour 2 (17/12/2026) non faites à l'audit

L'audit du 17/12 à 23 h 30 classait onze tâches du jour 2 « non faites ». Elles ont été reprises le 18/12/2026 sur la branche `axe1/j2-reprise`, avec un commit par tâche qui nomme la personne prévue au plan. Les mesures ont été faites sur le corpus synthétique régénéré (572 documents, 490 en développement) dans l'espace de travail de Claude, faute d'accès au PC du responsable pendant la séance.

Critère retenu, le même que pour le J1 : le livrable est dans `ai-service/axe1/`, un test automatique ou une mesure reproductible confirme ce qu'il annonce, et la suite complète passe (`ruff check`, `ruff format --check`, `mypy`, `pytest`).

| # | Personne | Tâche J2 | Livrable | Preuve | Constat principal |
|---|---|---|---|---|---|
| 1 | KWARISSA LADA Lydia | Auditer les images d'entrée | `controles/audit_images.py`, `audit_images_entree.{csv,json}`, `docs/1_1_corpus/audit_images_entree.md` | 6 tests ; 490 couvertures auditées | 483 sans anomalie ; 7 scans où l'estimateur d'inclinaison échoue (borne ± 3°) ; la netteté ne prédit pas le CER |
| 2 | DASSI Riostelle | Contrôle anti-fuite documenté | `controles/verifier_anti_fuite.py`, `anti_fuite_20261218.json`, `docs/1_1_corpus/controle_anti_fuite.md` | 6 tests ; verdict VALIDE | **Fuite trouvée et corrigée** : les caches gardaient le texte des 82 couvertures du test |
| 3 | KONO TCHOUMBA Jordan | Contrôler les transcriptions d'entrée du GRU | `controle_transcriptions.py`, `controle_transcriptions.{csv,json}`, `echantillon_transcriptions.csv`, doc | 6 tests ; 490 textes contrôlés | 489 conformes ; MNM-000400 a perdu sa page de garde (OCR `--psm 3`) ; 48 documents à relire à la main |
| 4 | KPOUMIE Amza | GRU : tokenizer, séquences, entraînement, inférence | `entrainer_gru.py`, `gru_v0.6.0.json`, `score_texte_validation_v0.6.0.json`, `docs/1_2_classification/branche_gru.md` | 3 tests ; poids rechargés à l'identique, empreintes publiées | Validation : AUC 1,0, rappel 1,0, précision 1,0 (corpus facile) |
| 5 | EVENGUE Philomène | Fusion, calibration, seuil motivé | `fusion.py`, `fusion_calibree.json`, `docs/1_2_classification/fusion_calibree.md` | 6 tests ; mesure imbriquée hors pli | Poids de l'image 0 : MobileNetV3 à l'AUC du hasard (0,50 à 0,52) |
| 6 | NGETCHOU Ivana | Environnement, versions, graines, reproductibilité | `integration_recette/verifier_environnement.py`, `docs/environnement_reproductibilite.md` | 4 tests ; même graine, écart 0 | Conflit `pypdf` racine/axe résolu dans l'axe ; conflit OpenCV signalé à la racine |
| 7 | TCHAKOENG DANDE Sosthène | Mapping des classes validé | `commun.contrats.INDICE_LABEL`, `cible_label`, `label_predit` ; `tests/test_mapping_classes.py` | 12 tests de bout en bout | Un label inconnu était rangé sans bruit dans « autre » ; chemins de l'index périmés |
| 8 | TCHATCHOUANG Aelle | Comparer prétraitements et augmentations image | `variantes_image.py`, `variantes_image.json`, `docs/1_2_classification/variantes_image.md` | 4 tests ; 6 variantes × 5 plis ; PR #55 d'Aelle intégrée (3 augmentations, backbone ImageNet gelé, un pli) | Réglage actuel : AUC 0,54 ; standardisation + augmentation : 0,85 (p = 0,015), au niveau de la ligne de base sur pixels |
| 9 | DILANGUE Franck | Rappel, précision, matrices de confusion, erreurs | `rapport_classification.py`, `rapport_classification.json`, doc | 2 tests | Fusion et GRU sans erreur ; image seule : rappel 0,80 et précision 0,46 |
| 10 | DJONTU MOAFO Géraud-René | Wrapper de prédiction robuste | `inference_classification.py`, `pipeline.py` (`traiter_lot`, `erreurs.json`) | 10 tests dont un lot avec PDF corrompu et PDF vide | Un PDF corrompu ne stoppe plus le lot ; repli par modalité |
| 11 | MATOUKAM CHOMSEM Mary | Robustesse du nettoyage et de la tokenisation | `tests/test_robustesse_texte.py`, `robustesse_gru.py`, `docs/1_2_classification/robustesse_texte.md` | 22 tests | **Deux pertes de mots corrigées** (ligature, trait d'union conditionnel) ; le GRU tient 10 % d'erreurs de caractères, mais pas un texte coupé au premier quart (rappel 0,58) |

Branche intégrée au passage : `axe1/1.2-bebey-predictionjson` (BEBEY, tâche J2 faite mais sans PR), avec un test pytest et le style de l'axe.

## Ce qui reste hors de portée de cette reprise

- **Relecture humaine** de l'échantillon de 48 transcriptions (KONO) : colonnes `relu_par` et `accord` à remplir.
- **Poids** : les poids du GRU v0.6.0 sont hors dépôt, comme le veut la règle, et leurs empreintes sont publiées. Il faut les relancer sur le PC du responsable (17 s) ou les y copier avant toute intégration dans la chaîne figée.
- **Branche image** : la variante retenue (standardisation + augmentation) doit encore entrer dans `ModeleMobileNet`, puis il faut relancer `experiences.py` et `fusion.py` (J3). La variante ImageNet gelée demande les poids torchvision, inaccessibles depuis l'espace de travail : à lancer sur Colab ou sur un PC qui les a (`--poids-imagenet`).
- Les tâches J2 classées « partielles » à l'audit (MENEHENOUE, TSAGUE, FOUODJI) n'entraient pas dans cette reprise.
