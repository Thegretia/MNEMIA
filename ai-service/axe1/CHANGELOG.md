# Journal des modifications de l'axe 1

Ce fichier suit le format [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/). Les numéros de version sont ceux de la chaîne figée (`resultats/version_v*.json`).

Chaque pull request de l'axe ajoute au moins une ligne dans la section « Non publié ».

## [Non publié]

### Ajouté

- Branche `axe1/1.6-tankeu-service-backend` (D27) : paquet installable `mnemia_axe1` pour le worker du backend (résultat en mémoire, statuts et noms de l'axe 2, modèles chargés une fois, confiance calibrée, texte par personne, filière, photos redressées et contrôlées, texte par page, délai) ; schéma `resultat_service`, `requirements-service.txt`, guide `docs/integration_backend.md` avec un patch pour l'axe 2, synthèse `docs/synthese_axe1.md` ; 33 tests. Sorties de la ligne de commande inchangées.
- Branche `axe1/1.5-tankeu-v120-principale` (D26) : v1.2.0 version par défaut, secours automatique par v1.0.0, version de la recette séparée dans `configs/axe1.yaml`, libellé « Encadreur école : » lu en entier ; 6 tests.
- Même branche (D25) : v1.2.0 accepte un fichier au nom quelconque et lit le résumé des vrais mémoires (`resume_reel.py`, `RegistreIdentifiants.reserver`) ; zones ramenées dans la page pour toutes les versions ; 17 tests.
- Branche `axe1/1.4-tankeu-colonne-filename` (D24) : colonne `filename` dans `catalogue.csv`, juste après `doc_id`, dans le pipeline, l'export et le contrat ; 7 tests. Modèles, prédictions et extractions inchangés.
- Branche `axe1/1.5-tankeu-mesure-vrais-memoires` (D23) : première mesure sur 60 vrais mémoires (v1.0.0 0,388, v1.1.0 0,621, v1.2.0 0,793 de champs exacts en contrôle) ; v1.2.0 candidate (`normalisation_couverture.py`, `HeuristiqueCouvertures`, page ramenée à l'A4, rotation vérifiée) ; `donnees_reelles/comparer_versions.py`.
- Branche `axe1/1.5-tankeu-finition-livraison` (D22) : autorisation d'ouverture reçue de LINAMOU ; évaluation scellée corrigée avant l'ouverture (catalogue publié, PDF illisible toléré, intervalles de O2 et O3), répétition générale, colonne du test scellé dans le rapport, licence de PyMuPDF clarifiée et vérifiée par un test, contrôle de style ramené de 280 violations à 0.
- Branche `axe1/1.5-tankeu-pipeline-vrais-memoires` : pipeline complet pour les vrais mémoires, version candidate v1.1.0 (règles sur les libellés, encadrants sur deux colonnes, YOLOv8n privé en arbitre, photos JPG et PNG en entrée, contrôle des crops et du catalogue), inscription d'une version publiée au registre, référence de recette sur v1.0.0, évaluation réelle sur une convention commune, géométrie des boîtes et galerie des erreurs, recensement des tâches (D19 à D21), 31 tests.
- Tâche 1.4 de NGETCHOU (branche `axe1/1.4-nguetchou-benchmark-ocr`) : benchmark exécuté avec ses réglages par défaut (Tesseract 0,46 s par page sur les zones, EasyOCR 2,69 s ; page entière 0,34 s contre 37,9 s), chemins de la documentation corrigés.
- Branche `axe1/1.3-tchatchouang-yolov8n-synthetique` (sous-axe `1.3`, auteure `Aelle`) : YOLOv8n entraîné sur 200 pages synthétiques, première mesure de l'axe sur 32 vraies pages (mAP@0,5 0,074) et diagnostic par zone ; méthodes extraites dans `diagnostic_zones.py` et `format_yolo/resserrage_boites.py`, 7 tests ; comparaison des poids d'un domaine à l'autre.
- Branche `axe1/1.3-tchakoeng-yolov8n-reel` (sous-axe `1.3`, auteur `TCHAKOENG FRANKY`, avec la PR #57) : gel des annotations V1 (182 pages, 721 boîtes), notebook et bilan de YOLOv8n entraîné sur un jeu de vraies couvertures et de couvertures fictives (mAP@0,5 0,969 sur 27 pages) ; statistiques réécrites sur les règles communes, 6 tests ; poids gardés hors dépôt.
- Branche `axe1/noumedem-jours-1-4` (sous-axes `1.1`, `1.3` et `1.4`, auteur `noumedem`) : reprise des PR #63, #65 et #66 fermées sans fusion et de l'archive des jours 1 à 4 ; variantes de prétraitement pour YOLOv8n, contrôle visuel des couvertures (490 pages, 0 anomalie), qualité des crops et inversion des bandeaux sombres, 30 tests.
- Branche `axe1/Tsague_nydhelle` (sous-axe `1.1`, tâches J3 à J5 de TSAGUE Nydhelle, commit d'origine déposé par `TCHAKOENG FRANKY`) : référentiel des labels et transcriptions (contrôle, gel, dictionnaire, modèles) ; à l'intégration, déplacé dans `donnees_reelles/controle_referentiel.py`, identifiants `MNM-` du registre, export vers `donnees_reelles.evaluation`, 13 tests.
- Branche `axe1/1.4-menehenoue-controle-ingestion` (sous-axe `1.4`, tâches J4 et J5 de MENEHENOUE Cyrielle, commit d'origine déposé par `LINAMOU`) : contrôle de l'extraction native et de l'ingestion ; le notebook ne s'exécutait pas (module commenté à l'export), son code devient `donnees_reelles/controle_ingestion.py`, identifiants du registre privé, 6 tests.
- Branche `axe1/1.4-bebey-cataloguecsv` (sous-axe `1.4`, auteur `loicedgerunner`) : assemblage de `extraction.json` et export de `catalogue.csv` contrôlé (`sous_axe_1_4_extraction/export_catalogue.py`), 49 tests ; à l'intégration, manifeste de la chaîne par défaut, types pour mypy, fins de ligne CRLF préservées ; essai sur 45 mémoires sans erreur.
- Branche `prudencia-crops-natifs` (PR #72, sous-axe `1.4`, autrice `Fouodji Prudencia`) : test des crops sur les champs natifs ; à l'intégration, passage par `extraire_natif` et par les boîtes réelles du détecteur sur 27 mémoires numériques (heuristique 106 zones sur 108, YOLOv8n 107), images générées non versionnées, 4 tests.
- Branche `prudencia-transcriptions-natives-gru` (PR #67, sous-axe `1.1`, autrice `Fouodji Prudencia`) : contrôle des transcriptions natives de 162 vrais PDF et construction du dossier privé sans doublons ; à l'intégration, scripts rangés dans `donnees_reelles/`, identifiants `MNM-4XXXXX` du registre, alerte sur les PDF de moins de 3 pages, fausses alertes de police écartées, 7 tests.
- Branche `axe1/1.3-menehenoue-controle-coherence-dataset` (PR #73, sous-axe `1.3`, autrice `Cyrielle Mene`) : contrôle de cohérence des images et des labels YOLO (`sous_axe_1_3_detection/format_yolo/controle_coherence_dataset.py`), 8 tests ; à l'intégration, bilan relancé sur le jeu de la chaîne : 226 images, 904 boîtes, 0 erreur.
- Livraison v1.0 (le 19/12, branche `axe1/1.5-linamou-livraison-v1`) : chargement de la chaîne depuis la version publiée sans registre (`integration_recette/version_publiee.py`, `pipeline.py --source`, manifeste `modeles_publies/v0.5.0/version.json`) ; jeu de démonstration (`integration_recette/jeu_demonstration.py`) ; chiffrement de l'archive du test scellé (`sous_axe_1_1_corpus/chiffrer_scelle.py`, dépendance `cryptography`) ; mesure de MobileNetV3 en transfert ImageNet (`comparer_transfert.py`, D16) et branche image au format de la chaîne (`transfert_imagenet.py`, `entrainer_candidat_plan.py`) ; remise à l'endroit des pages tournées (`commun/orientation.py`, `experience_orientation.py`, règle 10, D17) ; entraînement de YOLOv8n sur GPU (`MNEMIA_YOLO_PERIPHERIQUE`) ; notebooks Colab des poids YOLOv8n et du chiffrement du scellé ; partie axe 1 du README racine, de `docs/architecture.md`, `docs/contrat-donnees.md` et `docs/journal.md` ; tests associés.
- `sous_axe_1_3_detection/yolo/entrainement_reproductible.py` et `docs/1_3_detection/environnement_yolo.md` : entraînement de YOLOv8n avec environnement décrit, journal et reprise automatique, avec ses tests.
- `sous_axe_1_4_extraction/benchmark_ocr.py` et `docs/1_4_extraction/benchmark_ocr.md` : benchmark reproductible du temps CPU de Tesseract et d'EasyOCR, avec ses tests. Aucune mesure du projet n'est encore produite.
- Branche image retenue de la classification : `ModeleMobileNetStandardiseAugmente` (`mobilenetv3_std_aug`, vignettes standardisées, augmentation, 40 époques), désignée dans `configs/axe1.yaml` (`classification.branche_image`) ; `analyse.py`, `fusion.py` et `rapport_classification.py` la lisent ; relance complète : AUC 0,867 en validation croisée (le 18/12, branche `axe1/j3-cloture`, auteur `aurelien-sema`).
- `docs/validation_j3.md` : état des tâches du jour 3.
- `commun/corpus.py` et `docs/1_1_corpus/identifiants_chaine.md` : lecteur commun du corpus (identifiants `MNM-XXXXXX`, découpage de l'équipe, boîtes au contrat) et plages d'identifiants réservées (démonstration, jouets, scans simulés).
- Travaux hors chaîne alignés sur le corpus de la chaîne (le 18/12, auteur `aurelien-sema`) : index du classifieur sur les 490 documents du développement ; pipeline image identifié par le nom de fichier, mode `--corpus` et forme portrait 320 x 224 ; branche MobileNetV3 lisant le corpus, sous-commande `cv` au protocole de `experiences.py` ; scans simulés en `MNM-5xxxxx` à `MNM-8xxxxx` avec manifeste et annotations au contrat ; `yolo/` lisant le contrat et `decoupage.json` et écrivant `predictions.json` au contrat ; contrôle de la normalisation GRU sur les 392 textes d'entraînement.
- Branche `noumedem-entrainement-mnm` (sous-axe `1.2`, auteur : voir `git log`) : choix du checkpoint par AUC de validation, notebook d'entraînement sur le corpus MNM (AUC 0,930 au pli 0, époque choisie sur ce pli).
- Branche `axe1/1.2-evengue-cnn-rnn` (tâches J2 à J5 d'EVENGUE Philomène, intégrées aux entrées et sorties de la chaîne par `aurelien-sema` le 18/12) : fusion, calibration et seuil sur la validation (`sous_axe_1_2_classification/pilotage_fusion_validation.py`, configuration figée par SHA-256) ; grille par classe et seuils de confiance de la détection (`sous_axe_1_3_detection/evaluation_zones_yolo.py`) ; rapport d'exactitude O3 par catégorie d'erreur (`sous_axe_1_4_extraction/rapport_exactitude_o3.py`, 95,11 % en validation, égal au chiffre de la chaîne) ; recette O1 de la fusion figée sur les sorties du test gardées en privé (`integration_recette/recette_o1_test_scelle.py`) ; `evaluer_test_scelle.py` conserve ces sorties dans `<données>/scelle/evaluation_<version>/` ; tests `tests/test_evengue_evaluation.py`.
- Branche `axe1/1.1-dassi-splits` (sous-axe `1.1`, autrice : voir `git log`, Git `Riostelle-Delaure`) : procédure des splits et du test scellé, liste de contrôle et `sous_axe_1_1_corpus/splits_dassi/generer_splits_mnemia.py` ; intégration (auteur `aurelien-sema`) : entrées au contrat (`documents.json`, `MNM-`, `groupe`), proportions de `configs/axe1.yaml`, archive tar déterministe comme `decoupage.py`, sortie refusée dans le dépôt, 9 tests, essai sur le développement.
- Branche `axe1/1.3-bebey-predictionjsondetection` (PR #62, sous-axe `1.3`, auteur `loicedgerunner`) : assemblage et validation d'un `predictions.json` de détection au contrat (`sous_axe_1_3_detection/predictions_detection.py`) et ses 50 tests ; intégration du 19/12 par `aurelien-sema` : manifeste et découpage de la chaîne par défaut, types pour mypy, `docs/1_3_detection/predictions_detection.md`.

### Modifié

- `tests/test_ocr_crops.py` : tests du recadrage par zone et de l'OCR par crop avec un faux moteur (boîte au bord, boîte trop petite, zone absente, OCR vide, aucune zone), règle RG06 ; un test Tesseract réel ignoré si Tesseract est absent et un `xfail` pour la classe `titre`, inconnue de `CHAMP_PAR_ZONE` (le 19/12, sous-axe 1.4). Correction à la revue (`aurelien-sema`) : `extraire.py` ramène le nom de classe à sa forme canonique (`nom_canonique`, « titre » vers THEME) et ignore une classe hors contrat au lieu de lever `KeyError` ; le `xfail` devient un test passant.
- Inventaire des vrais mémoires (D14) : la signature des quasi-copies est prise sur la première des trois premières pages qui compte au moins 100 caractères ; une page de dédicace ne fusionne plus deux mémoires distincts. Paramètres `longueur_min_signature` et `pages_max_signature` dans `configs/axe1.yaml`, deux tests.
- Inventaire des vrais mémoires (D15) : les fichiers d'un même mémoire sont reliés par le fichier privé `liens_memoire.csv` et le partage développement et lot scellé se fait par mémoire ; colonne `memoire` dans le manifeste privé, deux tests.
- `notebooks/colab_donnees_reelles.ipynb` : clone `axe1/integration`, applique les correctifs déposés dans le dossier privé, n'inventorie que `01_PDF_natifs` et `02_PDF_scannes` (les extraits de pages de garde restent hors inventaire) et vérifie la présence du registre et des liens.
- `integration_recette/figer_version.py` : un candidat dont les poids ne sont pas publiés n'est plus inscrit ; le gel depuis un clone neuf avec `modeles_publies/v0.5.0` ne s'arrête plus sur l'absence de `mobilenetv3_std_aug`.
- Identifiants `DOC-`, `SYN_M_`, `TOY_M_` et suffixe `_SCAN` retirés des modules du corpus synthétique ; `tests/test_construire_index.py` remplacé par `tests/test_corpus_mnm.py`.
- Nomenclature unique `MNM-XXXXXX` dans tout l'axe (seconde passe du 18/12, auteur `aurelien-sema`) : plages réservées révisées (lots nommés, démonstration, jouets, documents réels, scans simulés) ; registre privé `RegistreIdentifiants` pour les documents réels (inventaire du manifeste, `donnees_reelles/inventaire.py`, `decoupage_reel.py`, `pipeline.py --registre`) à la place de `DOC-` et `R` ; `valider_corpus.py` en `MNM-` par défaut ; rendu des pages et des couvertures, couvertures et « autres » synthétiques, kit d'annotation et lot témoin 1.3 alignés ; `renommer_vers_doc_id.py --lot` convertit les fichiers restés aux anciens noms ; résultats publiés du lot60b et des exemples convertis, table `resultats/1_1_corpus/correspondance_anciens_identifiants.csv`.
- `docs/1_2_classification/normalisation_gru.md` à jour : fonction branchée dans `modeles.normaliser_texte`, contrôle sur le corpus.

Branches intégrées le 17 décembre 2026 par `git merge --no-ff`, dans cet ordre. Les commits et leurs auteurs d'origine sont conservés dans l'historique Git : `git log --no-merges origin/axe1/integration..<branche>` les liste. Un auteur n'est cité ici que par son login GitHub, et seulement quand l'identifiant Git des commits est ce login ; sinon, consulter `git log`.

- `nerge-mobilenet-entrainement` (sous-axe `1.2`, auteur : voir `git log`) : branche image MobileNetV3 (`branche_image_mobilenetv3.py`), générateur de documents « autre » provisoires (`autres_provisoires.py`), notebook d'entraînement Colab, documentation et tests.
- `feature/axe1-texte-natif-prudencia` (sous-axes `1.1` à `1.4` et recette, 22 commits dont 21 signés `Claude` ; auteur : voir `git log`) : paquet `ai-service/axe1/` complet, du corpus synthétique à la version figée v0.5.0 (137 fichiers).
- `tchatchouang-aelle-regles-identifiants` (sous-axe `1.3`, auteur : voir `git log`) : règles de construction des `document_id` (`docs/1_1_corpus/regles_identifiants.md`).
- `feature/AX1-annotation-kit` (sous-axe `1.1`, auteur `KonoTJ`) : scripts de répartition en lots et de contrôle des annotations, classes et `data.yaml`, guide d'annotation, choix de l'outil, gabarit de rapport de contrôle, note de passation.
- `axe1/tchakoueng-franky-classes-protocole-boites-yolo` (sous-axe `1.3`, auteurs : `KonoTJ` et voir `git log`) : classes YOLO figées, protocole d'annotation des boîtes, vérificateur d'export, exemple synthétique.
- `tchatchouang-aelle-yolo-lot-temoin` (sous-axe `1.3`, auteur : voir `git log`) : lot témoin de 5 pages fictives au format YOLO (images, labels, aperçus, classes), vérificateur, notebook de préparation.
- `tchatchouang-aelle-manifeste` (sous-axe `1.1`, auteur : voir `git log`) : scripts d'inventaire, de vérification et de fusion du manifeste, documents factices de test.
- `ivana-controle-automatiaue-fichiers` (sous-axe `1.2` d'après le plan, code rangé en `1.1`, auteur `IvanaNie`) : contrôle automatique du corpus (`valider_corpus.py`) et ses tests, journal de validation.
- `cyrielle-rendu-couvertures` (sous-axe `1.1`, auteur : voir `git log`) : rendu des pages de garde de PDF pilotes avec contrôle qualité, rendu des pages de 60 PDF synthétiques (`rendu_pages.py`), rapports, index des pages, tests.
- `philomene_coherence_labels` (sous-axe `1.2` d'après le plan, code rangé en `1.1`, auteur : voir `git log`) : audit de cohérence des labels du corpus synthétique (`verifier_labels.py`) et sa documentation. Contenu de son CHANGELOG repris plus bas.
- `axe1/Tsague_nydhelle` (sous-axe `1.1`, auteur `tsaguenydhelle-ctrl`) : dictionnaire d'étiquettes et des classes, préparation de `apport.csv`, enrichissement du manifeste.
- `albane-ocr-preparation` (sous-axe `1.4`, auteur `albane614`) : rapport de préparation OCR du premier jour.
- `axe1/1.3-halimatou-controle-coherence-ids` (sous-axes `1.3` à `1.4` et recette, auteure : HALIMATOU Sadiya) : contrôle de cohérence des `doc_id` du dataset de détection, de `extraction.json` et de `catalogue.csv`, et inventaire final avec SHA-256 (`verifier_coherence.py`), documentation et 10 tests.

Passe 2, le 17 décembre 2026 : branches poussées avant le gel de 14 h, intégrées de la même façon (`git merge --no-ff`, auteurs conservés).

- `miguel-ocr-metadonnees` (PR #39, sous-axe `1.2`, auteur `miguelrony88-cmd`) : normalisation conservatrice du texte pour le GRU (`sous_axe_1_2_classification/normalisation_gru.py`) et ses tests.
- `axe1/djontu-rene-scans-synthetiques-tracables` (PR #40, sous-axe `1.1`, auteur Git sous son nom complet) : simulation de scans traçables, PDF de démonstration, contrôle de lot (`sous_axe_1_1_corpus/generateurs/scans_synthetiques/`), documentation et tests.
- `axe1/djontu-rene-detection-prediction-robuste` (PR #41, sous-axe `1.3`, même auteur) : chaîne YOLOv8n (conversion du contrat, entraînement, prédiction robuste, mAP) dans `sous_axe_1_3_detection/yolo/`, repli par régression de zones dans `sous_axe_1_3_detection/repli/`, `configs/yolo.yaml`, fiche modèle, guide d'annotation des zones, décision G3, tests.
- `axe1/1.2-halimatou-manifeste-index` (sous-axe `1.2`, auteur Git sous son nom complet) : index d'entrée du classifieur (`sous_axe_1_2_classification/construire_index.py`), index et manifeste des exemples dans `resultats/1_2_classification/`, rapport, tests.
- `feature/AX1-annotation-regle-unique-lots-controle-j2` (sous-axe `1.1`, auteur `KonoTJ`) : règle unique v1.1 (une boîte par classe), scripts de répartition des lots, d'alignement des labels, de contrôle d'export, d'accord inter-annotateurs et de renommage vers les `document_id` ; livrables J2 dans `docs/1_1_corpus/annotation_j2/`.
- `prudencia-typologie-texte-natif` (sous-axe `1.4`, auteur Git sous son nom complet) : script d'analyse de la typologie du texte natif (`sous_axe_1_4_extraction/analyse_texte_natif.py`), script de mesure de l'exactitude des champs (`mesure_exactitude.py`) et rapport (`docs/1_4_extraction/rapport_typologie_texte_natif.pdf`, agrégats seulement).

Reprise des tâches J3 à J5 de DASSI (branche `axe1/1.1-dassi-reprise-j3-j5`) :

- `sous_axe_1_3_detection/controle_decoupages_detection.py` (sous-axe `1.3`) : contrôle des découpages du jeu de détection (parties disjointes, absence de document du test, doublons, étiquettes, `data.yaml`) et gel de la configuration par empreintes, avec sa documentation et ses tests.
- `integration_recette/reference_recette.py` (recette) : référence figée de la recette (`resultats/recette/reference_recette.json`) et contrôle des conditions d'ouverture du test scellé sans l'ouvrir, avec sa documentation et ses tests.
- Intégration (auteur `aurelien-sema`) : noms de classes comparés sous leur forme canonique (`THEME` = `titre`) dans le contrôle et dans `yolo/detecteur.py`, qui refusait les poids entraînés sur l'export de la chaîne ; configuration de détection figée et contrôle exécutés sur le corpus (VALIDE, 181 + 45) ; référence de recette régénérée ; contrôle avant ouverture du 18/12 : NON PRET (archive d'origine, promotion).

Rescellement du test synthétique (branche `axe1/1.1-linamou-rescellement`) :

- `sous_axe_1_1_corpus/scelle/test_scelle_v1.sha256`, `resultats/1_1_corpus/bilan_decoupage.json` et `docs/fiche_donnees.md` portent l'empreinte de l'archive régénérée le 19/12 ; décision D13 du journal ; trace dans `resultats/1_1_corpus/rescellement_20261219.json`.

Outillage et documentation :

- `README.md`, `CONTRIBUTING.md`, ce `CHANGELOG.md` et l'index `docs/README.md` de l'axe ; `ai-service/README.md`.
- `.github/CODEOWNERS`, modèle de pull request `.github/PULL_REQUEST_TEMPLATE/axe1.md`, CI `.github/workflows/axe1-ci.yml` (ruff et pytest, Python `3.13`, PyTorch CPU, Tesseract).
- `.gitignore` de l'axe (journaux, caches, données du module `ocr_archivage`, manifeste réel).

Tâches J1 (16/12) reprises le 18 décembre 2026 sur la branche `aurelien-structure-annotation` (auteur `aurelien-sema`), avec les données du Drive de l'équipe :

- HALIMATOU Sadiya, manifeste et identifiants : inventaire complet de tous les formats (Word et archives signalés au lieu d'être ignorés, fichiers système écartés), option `--source-kind`, bilan sans nom de fichier, import du vérificateur en module ; tableau des quatre conventions d'identifiants dans `docs/1_1_corpus/regles_identifiants.md` ; `tests/test_manifeste.py` rempli (8 tests).
- KWARISSA LADA Lydia, typologie : `sous_axe_1_1_corpus/manifeste/typologie.py` (numérique, scanné, mixte, image ; doublons exacts et quasi-copies ; lisibilité par résolution, netteté et contraste ; tableau des anomalies), `docs/1_1_corpus/typologie.md`, 4 tests.
- DASSI Riostelle, découpage et scellement : `sous_axe_1_1_corpus/decoupage_reel.py` (groupes avec pièces séparées d'un même mémoire, exclusions motivées, tirage stratifié du protocole des vrais mémoires, contrôles anti-fuite, archive tar déterministe anonymisée et SHA-256, commande `verifier`), `docs/1_1_corpus/decoupage_reel.md`, 7 tests.
- KPOUMIE Amza, transcriptions : schéma `transcriptions` dans `commun/contrats.py` et `contrats/transcriptions.schema.json`, générateur et vérificateur `sous_axe_1_1_corpus/transcriptions.py`, `docs/1_1_corpus/transcriptions.md`, 5 tests.
- TCHAKOENG DANDE Sosthène, classes et boîtes : protocole 1.1 et contrôle de LOT01 repris de sa branche, règles de coordonnées `sous_axe_1_3_detection/format_yolo/regles_boites.py`, contrôle d'une boîte par classe dans `verifier_export.py`, test de concordance des cinq fichiers de classes, 11 tests.

Intégrées le 18 décembre 2026 (`git merge --no-ff`, auteurs conservés), avec une correction en commit séparé quand il en fallait une :

- `axe1/1.1-linamou-lot-lisible` (sous-axe `1.1`, auteur : voir `git log`) : classement des pages scannées par lisibilité (`lot_lisible.py`), fichiers `lot_scanne_lisible.csv` et `parametres_pretraitement.yaml`, constante `SIGMA_FOND`, document `docs/1_1_corpus/lot_scanne_lisible.md`.
- `axe1/docs-linamou-guide-integration` (transverse, auteur : voir `git log`) : guide d'intégration pour les axes 2 et 3 et état de livraison de la version v0.5.0.
- `axe1/1.3-dongtsague-correspondance-zones-champs` (PR #52, sous-axe `1.3`, auteur `miguelrony88-cmd`) : correspondance entre les quatre zones et les champs de métadonnées, documentation et tests. Correction : fichiers rangés sous `ai-service/axe1/` et renommés sans espaces (le test ne pouvait pas importer le module), année en texte comme le contrat `extraction.json`, alias `titre` accepté.
- `axe1/1.2-menehenoue-pipeline-image` (PR #51, sous-axe `1.2`, autrice Cyrielle Mene) : pipeline image pour MobileNetV3 (rendu, 224 x 224, normalisation ImageNet, contrôle, traitement par lot), index du lot60b, rapport, tests. Correction : import du module dans le test (erreur à la collecte), mode par défaut `stretch` bilinéaire identique à l'entraînement de `branche_image_mobilenetv3.py`, test de concordance, rapport renommé en minuscules.
- `axe1/1.1-tchatchouang-tests-manifeste` (sous-axe `1.1`, tâche J1 de HALIMATOU, auteure : voir `git log`) : tests complémentaires du manifeste (images valides, corrompues et vides, fuite entre splits, valeurs interdites, fichier supprimé après l'inventaire).
- `axe1/1.2-aelle-augmentation` (sous-axe `1.2`, auteure : voir `git log`) : comparaison de trois augmentations d'image (A, B, C) sur la validation, avec notebook, tableau et README (PR #55, intégrée le 18/12 dans `axe1/j2-reprise`). Rangement : `notebooks/1_2_augmentation_aelle.ipynb`, `resultats/1_2_classification/augmentation_aelle_comparatif.csv`, `docs/1_2_classification/augmentation_aelle.md`, chemins de sortie du notebook mis à jour ; `requirements-colab.txt` complété (`reportlab`, `pymupdf`, `pypdf`), comme signalé dans la PR.

Validation des tâches J1 le 18 décembre 2026 (auteur `aurelien-sema`, branche `validation-j1`), bilan dans `docs/validation_j1.md` :

- tests automatiques ajoutés pour les livrables J1 qui n'en avaient pas : étiquettes (TSAGUE), kit d'annotation (KONO), lot témoin (TCHATCHOUANG), préparation OCR (MATOUKAM), typologie texte natif (FOUODJI), rendu des pages de garde (MENEHENOUE), export documents.json (BEBEY), audit des labels (EVENGUE) ;
- `sous_axe_1_1_corpus/mesure_cer_scans.py` : erreur de caractères mesurée sur toutes les pages scannées du développement ; `lot_lisible.py` l'utilise pour les pages hors échantillons ;
- `controles/verifier_labels.py` : lecture du corpus au format des contrats et commande en ligne ; rapport du corpus régénéré `resultats/1_1_corpus/coherence_labels_20261218.json` ;
- `docs/1_1_corpus/dictionnaire_classes.md` v1.0 : points « à confirmer » tranchés avec leur source.

Reprise des tâches J2 non faites à l'audit du 17/12, le 18 décembre 2026 (auteur `aurelien-sema`, branche `axe1/j2-reprise`, un commit par tâche), bilan dans `docs/validation_j2.md` :

- `axe1/1.2-bebey-predictionjson` (sous-axe `1.2`, auteur `loicedgerunner`) intégrée : `verifier_predictions.py` ; suite : style de l'axe, test pytest, doc renommée `validation_predictions.md` ;
- `axe1/tchakoueng-franky-classes-protocole-boites-yolo` (dernier commit de TCHAKOENG) enregistrée comme fusionnée : son contenu était déjà sous `ai-service/axe1/` ;
- KWARISSA : `controles/audit_images.py`, audit des 490 couvertures d'entrée ;
- DASSI : `controles/verifier_anti_fuite.py`, rapport `resultats/1_1_corpus/anti_fuite_20261218.json` ;
- KONO : `controle_transcriptions.py`, contrôle des 490 textes d'entrée du GRU et échantillon de relecture ;
- KPOUMIE : `entrainer_gru.py`, GRU v0.6.0 entraîné et rechargé à l'identique, `score_texte` de validation ;
- EVENGUE : `fusion.py`, fusion calibrée MobileNetV3 + GRU et seuils de fusion et de repli ;
- NGETCHOU : `integration_recette/verifier_environnement.py`, `docs/environnement_reproductibilite.md` ;
- TCHAKOENG : correspondance unique des classes (`commun.contrats.INDICE_LABEL`, `cible_label`, `label_predit`) ;
- TCHATCHOUANG : `variantes_image.py`, comparaison des prétraitements et augmentations de la branche image ;
- DILANGUE : `rapport_classification.py`, rapport hors pli ;
- DJONTU : `inference_classification.py`, décision commune et `traiter_lot` ;
- MATOUKAM : `tests/test_robustesse_texte.py`, `robustesse_gru.py`.

### Modifié

- `sous_axe_1_4_extraction/ocr.py` : `OMP_THREAD_LIMIT=1` n'est plus posé à l'import mais seulement autour de l'appel à Tesseract (`fils_tesseract_limites`) ; posé à l'import, il bloquait indéfiniment l'entraînement PyTorch quand torch était importé après ce module (suite de tests bloquée dès l'ajout de `test_benchmark_ocr.py`, test de régression `tests/test_ocr_fils.py`).
- `modeles.normaliser_texte` passe d'abord par `normalisation_gru.nettoyer_texte_gru` : la ligature « ﬁ » et le trait d'union conditionnel ne font plus perdre de mots (effet aussi sur le TF-IDF publié en v0.5.0, dont le prétraitement est cette fonction).
- `donnees.charger_jeu` et `analyse.py` refusent un label hors contrat au lieu de le ranger dans « autre ».
- `integration_recette/pipeline.py` : un PDF en erreur ne stoppe plus le lot (`erreurs.json`), une modalité illisible laisse l'autre décider, scores arrondis à 4 décimales, document classé sur l'image seule envoyé en vérification.
- `decoupage.py` : purge, au scellement, des caches du test (signatures de doublons qui gardaient le texte des 82 couvertures du test, vérité des doublons injectés).
- `requirements.txt` : `pypdf` 7.4.0, aligné sur la racine du dépôt.
- `resultats/1_2_classification/index_classifieur.csv` : chemins des images mis à jour après la restructuration.
- `manifeste/construire_documents_json.py` : `doc_id` pris dans `document_id` du manifeste (et non dans le nom du fichier), support déduit de la typologie, copies dans deux splits refusées.
- `generateurs/rendu_couvertures.py` : export de notebook converti en module exécutable, retiré des exclusions ruff et mypy.
- `scan.py` : dates des PDF scannés figées ; deux générations du corpus donnent les mêmes octets.
- `controles/valider_corpus.py` et `resultats/1_1_corpus/validation_corpus_20261217.json` : plus de chemin local absolu (nominatif) dans le journal.
- `verifier_lot_temoin.py` et `docs/1_3_detection/lot_temoin.md` : une seule boîte par classe et par page, comme le guide d'annotation 1.1 (les encadrants en deux blocs ne donnent plus deux boîtes).

- Restructuration : tout le code et toute la documentation de l'axe sont rangés sous `ai-service/axe1/`, par sous-axe, avec `git mv` dans des commits qui ne contiennent que des déplacements (`git log --follow` retrouve l'historique). Anciens emplacements : `ai-service/classification/`, `ai-service/detection/`, `ai-service/pipeline/`, `ai-service/annotation-1.1/`, `axe1/ocr/`, `scripts/`, `docs/`, `tests/`, `test_corpus/` et la racine du dépôt.
- Fichiers renommés en français : `synthetic_covers.py` devient `couvertures_synthetiques.py`, `render_cover.py` devient `rendu_couvertures.py`, `validate_corpus.py` devient `valider_corpus.py`, `verification_labels.py` devient `verifier_labels.py`, `verif_scans_ocr.py` devient `verifier_scans_ocr.py`, `build_documents_json.py` devient `construire_documents_json.py`, `enrich_manifest.py` devient `enrichir_manifeste.py`, `image_branch.py` devient `branche_image_mobilenetv3.py`, `provisional_others.py` devient `autres_provisoires.py`, `lot_temoin/verifier.py` devient `format_yolo/verifier_lot_temoin.py`.
- Imports et chemins corrigés après les déplacements, sans changement de logique : tests importés par le paquet, `autres_provisoires.py` importe `couvertures_synthetiques` par le paquet, `verifier_lot_temoin.py` lit le lot dans `format_yolo/lot_temoin/`, configuration OCR lue dans `configs/ocr_archivage.yaml`, cellules d'import du notebook MobileNetV3 (non réexécuté), lignes d'usage des docstrings et des documents d'usage.
- `docs/1_1_corpus/manifeste.md` réunit les deux README du manifeste (`scripts/corpus/` et `scripts/manifeste/`).
- `requirements.txt` : ajout de `pymupdf==2.2`, `pypdf==6.17.0` et `pdf2image==1.17.1`, repris des requirements des scripts intégrés et du `requirements.txt` racine. `requirements-colab.txt` : ajout de `matplotlib==3.11.2` pour la branche image.
- Versions divergentes trouvées pendant la fusion des requirements. Les versions figées de l'axe sont gardées :
  - `numpy` : axe `2.5.5` ; module OCR `2.5.3` ; rendu des pages `2.5.4`.
  - `pillow` : axe `13.0.0` ; module OCR `13.0.0.post1`.
  - `PyYAML` : axe `6.0.5` ; module OCR `6.0.3` ; lot témoin `6.0.4`.
  - `matplotlib` : axe `3.11.2` ; lot témoin `3.10.0`.
  - `opencv-python-headless` : axe `5.1.0.95` ; module OCR `5.0.0.93`.
  - `pypdfium2` : axe `5.15.2` ; module OCR `5.14.0`.
  - `reportlab` : axe `5.1.3` ; module OCR `5.0.1`.
  - `pytest` : axe `9.2.0` ; module OCR `9.1.1`.
  - `pypdf` : module OCR `6.17.0` (retenu) ; `requirements.txt` racine `7.4.0`.
  - Branche image : `torch`, `torchvision`, `pillow`, `numpy`, `matplotlib` et `pandas` non figés à l'origine ; `pandas` reste à figer.
- `pyproject.toml` : exceptions ruff et mypy ciblées par fichier, et exclusion de `ruff format`, pour le code intégré dont le style d'origine est conservé ; `rendu_couvertures.py` (export de notebook, pas du Python valide) est exclu du lint.

- Passe 2 : déplacements seuls (`git mv`) des six branches ci-dessus, puis correction des chemins d'import des tests et des scripts YOLO (le repli lit `common.py` dans `yolo/`, `train_yolo.py` lit `configs/yolo.yaml` à la racine de l'axe), des valeurs par défaut de `construire_index.py`, des lignes d'usage et des liens de documentation ; le lien de l'entrée « 17 déc. 2026 · Sous-axe 1.3 » du `docs/journal.md` racine pointe vers le nouveau chemin.
- `.gitignore` : les motifs larges ajoutés à la racine par deux branches (`labels/`, `annotations/`, `manifest*.csv`, `test.txt`, `resultats*/`…) masquaient aussi des fichiers légitimes de l'axe (labels YOLO, manifestes de test, `resultats/`). Ils sont limités au dossier `sous_axe_1_1_corpus/annotation/` ou ancrés à la racine (`/DONNEES/`, `/resultats_v*/`, `/.vscode/`). Les règles qui protègent les registres nominatifs (`registre_lots*.csv`, `*_exclus.csv`) restent globales. Sorties YOLO (`runs/`, `weights/`, `*.pt`) ignorées dans l'axe.
- `pyproject.toml` : exceptions ruff, format et mypy de la passe 2, dans les mêmes conditions que pour la première intégration (style d'origine conservé, à résorber par les auteurs).

### Supprimé

- `scripts/manifeste/inventaire.py`, `fusionner_colonnes.py`, `verifier_manifeste.py` : doublons identiques octet pour octet des versions rangées dans `sous_axe_1_1_corpus/manifeste/`.
- `ai-service/pipeline/logs/validation_20261217_011851.log`, `validation_20261217_012645.log`, `validation_20261217_013601.log` : journaux d'exécution générés par `valider_corpus.py`.
- `ai-service/pipeline/logs/validation_20261217_012645.json` : rapport généré d'un passage antérieur (manifeste de test de 4 documents, verdict REFUSE). Le passage suivant (verdict VALIDE) est conservé dans `resultats/1_1_corpus/validation_corpus_20261217.json`.
- `.gitkeep` de `ai-service/classification/`, `ai-service/detection/`, `ai-service/pipeline/` (dossiers vidés par la restructuration) et de `ai-service/ocr/` (dossier vide, sans usage) : suppression prévue par le plan de restructuration.
- `data/synthetic/raw/.gitkeep` et `data/synthetic/processed/.gitkeep` : suppression prévue par le plan de restructuration, car les données de l'axe vivent dans `MNEMIA_AXE1_DONNEES`. Le `.gitignore` racine, hors périmètre, garde encore les règles qui les réautorisaient ; `data/` reste ignoré et utilisable en local. À confirmer par le responsable (restaurer ces deux fichiers ou nettoyer le `.gitignore` racine).
- Fichiers dont le contenu a été repris ailleurs : `ai-service/classification/requirements-image.txt`, `ai-service/detection/lot_temoin/requirements.txt`, `ai-service/pipeline/scripts/requirements.txt`, `axe1/ocr/requirements.txt`, `axe1/ocr/pytest.ini`, `axe1/ocr/.gitignore`, `scripts/manifeste/requirements.txt`, `scripts/manifeste/.gitignore`, `scripts/manifeste/README.md`, `CHANGELOG.md` racine.

- Passe 2 : `ai-service/detection/requirements.txt` et `scripts/scans_synthetiques/requirements.txt` (dépendances déjà figées, en versions compatibles, dans `requirements.txt` de l'axe) ; `ai-service/detection/.gitignore` (repris dans le `.gitignore` de l'axe).

### Contenu repris du CHANGELOG racine

Section « 1.1.0 - 2026-12-16 » de l'audit du corpus synthétique v1 (sprint SDIA du 14 au 20 décembre 2026 : catalogue des mémoires du département Informatique et Télécommunications, classification multimodale, fusion des scores, mode dégradé et audit du corpus synthétique v1). Le script cité s'appelle désormais `sous_axe_1_1_corpus/controles/verifier_labels.py`.

- Audit du corpus synthétique v1 (`verifier_coherence_labels.py`) : script de contrôle vérifiant l'unicité et la cohérence des `document_id` entre `manifest/documents.json` et `annotations.json`, l'origine explicite `source_kind: "synthetic"`, la présence des classes `memoire` et `autre`, l'équilibre des exemples par classe et par split (`train`, `validation`, `test`), la convention `bbox` `[xc, yc, w, h]` normalisée dans `[0.0, 1.0]` sur les 4 zones (`theme`, `auteurs`, `encadrants`, `annee`) ainsi que l'absence de fuite entre splits.
- Rapport de cohérence des labels : génération automatique des livrables `rapport_coherence_labels.txt` (rapport lisible avec statut `VALIDE` / `INCOHERENT`) et `rapport_coherence_labels.json` (rapport structuré).
- Documentation (`README.md`, devenu `docs/1_1_corpus/verification_labels.md`) : guide de référence couvrant les entrées, l'exécution, les sorties générées et les codes d'erreur et d'avertissement.

## [0.5.0] - 2026-12-16

Version figée de la chaîne, décrite par `resultats/version_v0.5.0.json` :

- Classification : modèle texte `tfidf_lr`, modèle image `pixels_lr`.
- Détection des zones : méthode `heuristique`.
- Extraction : moteur `tesseract`, marge de recadrage `0.005`, prétraitement `fond`.

Les empreintes SHA-256 des poids sont dans `resultats/poids_v0.5.0.sha256`.
