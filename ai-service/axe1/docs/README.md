# Index de la documentation de l'axe 1

Tous les documents de `ai-service/axe1/docs/`, regroupés par sous-axe. Chaque nouveau document ajoute ici sa ligne (voir `CONTRIBUTING.md`).
Les rapports datés et les historiques décrivent l'état à une date donnée et ne sont pas tenus à jour.

## Documents transverses de l'axe

| Document | Contenu |
|---|---|
| [synthese_axe1.md](synthese_axe1.md) | Travail réalisé par l'axe 1, versions, mesures, réformes du 24 décembre et limites : à lire en premier par les autres axes. |
| [integration_backend.md](integration_backend.md) | Mode d'emploi du paquet `mnemia_axe1` pour l'axe 2 : installation, point d'appel, correspondance avec la base, statuts, déploiement, patch proposé. |
| [regles_decision.md](regles_decision.md) | Règles de décision préenregistrées avant les expériences : principes statistiques communs, seuils, critères et ordre de simplicité pour chaque choix technique. |
| [pipeline_vrais_memoires.md](pipeline_vrais_memoires.md) | Pipeline complet étape par étape, version principale v1.2.0 et secours v1.0.0 : règles, rôle de YOLOv8n, mesures, limites. |
| [recensement_taches.md](recensement_taches.md) | Toutes les tâches du pipeline avec auteurs, état et preuve ; tâches restantes au nom de TANKEU SEMA Aurélien. |
| [journal_decisions.md](journal_decisions.md) | Historique daté des décisions techniques de l'axe 1 : options comparées, critères, résultats chiffrés avec incertitude, choix retenu et alternative écartée. |
| [plan_evaluation_scellee.md](plan_evaluation_scellee.md) | Plan de l'évaluation scellée : conditions d'ouverture de l'archive de test, calendrier, mesures, critères de réussite et procédure d'exécution. |
| [ouverture_test_scelle.md](ouverture_test_scelle.md) | Procédure d'ouverture du test scellé (LINAMOU), état des conditions, répétition générale. |
| [evaluation_vrais_memoires.md](evaluation_vrais_memoires.md) | Première mesure des versions sur 60 vrais mémoires, méthode, corrections de v1.2.0, limites (D23). |
| [recette_o1_test_scelle.md](recette_o1_test_scelle.md) | Recette O1 de la fusion figée (EVENGUE, J5) : garde-fous, sorties privées et résumé publié sans identifiant, après l'unique ouverture du test. |
| [protocole_donnees_reelles.md](protocole_donnees_reelles.md) | Protocole daté pour tester la version figée sur les vrais mémoires du département : confidentialité, inventaire, annotation, mesures et règles de décision. |
| [fiche_donnees.md](fiche_donnees.md) | Fiche du corpus synthétique v1 : nature, composition, processus de génération, dégradations simulées et limites d'usage des 572 documents générés. |
| [licences.md](licences.md) | Tableau des licences, versions et dates de publication des outils et poids utilisés par l'axe 1, relevés le 16 décembre 2026. |
| [registre_sources.md](registre_sources.md) | Registre des sources consultées pour l'axe 1, avec pour chacune le contenu lu et son statut de vérification. |
| [feuille_de_route.md](feuille_de_route.md) | Décrit le contenu de la version livrée v1.0 de l'axe 1 et liste les travaux reportés, avec leur raison et une estimation en jours-personne. |
| [rapport_axe1.pdf](rapport_axe1.pdf) | Rapport de l'axe 1 au format PDF. |
| [validation_j1.md](validation_j1.md) | Bilan de validation des dix-sept tâches du jour 1 : livrable, preuve (tests et mesures), statut, avec la régénération du corpus et la mesure de lisibilité de toutes les pages scannées. |
| [validation_j2.md](validation_j2.md) | Bilan de la reprise des onze tâches du jour 2 non faites à l'audit : livrable, preuve, constat principal par personne, et ce qui reste hors de portée. |
| [validation_j3.md](validation_j3.md) | État des dix-neuf tâches du jour 3 (détection) au 18/12 à 13 h 30 : faites, anticipées, partielles, à faire, et travaux qui avancent les jours suivants. |
| [environnement_reproductibilite.md](environnement_reproductibilite.md) | Contrôle des versions installées, des conflits entre les dépendances de la racine et de l'axe, du matériel et de la reproductibilité à graine fixe. |
| [guide_integration_axes_2_3.md](guide_integration_axes_2_3.md) | Guide d'intégration du pipeline pour les axes 2 et 3 : installation, appel, sorties et correspondance avec la base, performances mesurées, limites et licences. |
| [etat_livraison_v0.5.0.md](etat_livraison_v0.5.0.md) | État de l'axe 1 au 17 décembre 2026 : travaux terminés, étapes restantes, protocole des étapes finales et limites connues. |
| [livraison_noumedem_jours_1_4.md](livraison_noumedem_jours_1_4.md) | Correspondance entre les livrables des jours 1 à 4 de NOUMEDEM et la chaîne, état de chacun. |
| [reference_recette.md](reference_recette.md) | Référence figée de la recette (empreinte publiée, composition du test, seuils, preuves de validation), contrôle des conditions d'ouverture du test scellé et procédure du 20 décembre. |

## Fiches des modèles de la version figée v0.5.0 (`fiches_modeles/`)

| Document | Contenu |
|---|---|
| [fiches_modeles/chaine_complete.md](fiches_modeles/chaine_complete.md) | Fiche de la chaîne complète v0.5.0 : temps de traitement sans GPU par page et par document, et liste des composants. |
| [fiches_modeles/classification_pixels_lr.md](fiches_modeles/classification_pixels_lr.md) | Fiche du classifieur de secours sur pixels réduits : identité, usage prévu, données d'entraînement, performances, limites et précautions de sécurité. |
| [fiches_modeles/classification_tfidf_lr.md](fiches_modeles/classification_tfidf_lr.md) | Fiche du classifieur principal TF-IDF et régression logistique : identité, usage, données d'entraînement, performances mesurées, limites et sécurité du fichier. |
| [fiches_modeles/detection_heuristique.md](fiches_modeles/detection_heuristique.md) | Fiche du détecteur heuristique des zones de couverture : règles de mise en page, conception, performances par classe et limites. |
| [fiches_modeles/extraction_tesseract.md](fiches_modeles/extraction_tesseract.md) | Fiche de l'extraction OCR par Tesseract : configuration, usage sur les scans, taux d'erreur, champs exacts, temps de calcul et limites. |

## Figures (`figures/`)

| Document | Contenu |
|---|---|
| [figures/figure_1_courbe_apprentissage.png](figures/figure_1_courbe_apprentissage.png) | Figure : courbe d'apprentissage de la classification. |
| [figures/figure_2_pretraitement_cer.png](figures/figure_2_pretraitement_cer.png) | Figure : taux d'erreur de caractères selon le prétraitement OCR. |
| [figures/figure_3_marge_recadrage.png](figures/figure_3_marge_recadrage.png) | Figure : effet de la marge de recadrage des zones sur l'extraction. |
| [figures/figure_4_detection_map.png](figures/figure_4_detection_map.png) | Figure : mAP des détecteurs de zones comparés. |

## Sous-axe `1.1` : corpus, manifeste, annotation (`1_1_corpus/`)

| Document | Contenu |
|---|---|
| [1_1_corpus/annotation_decision_outil.md](1_1_corpus/annotation_decision_outil.md) | Compare CVAT et LabelImg sur une couverture test et donne le protocole de vérification de l'export YOLO qui motive le choix d'outil d'annotation. |
| [1_1_corpus/annotation_passation.md](1_1_corpus/annotation_passation.md) | Note de passation datée du 16/12/2026 : état d'avancement des lots d'annotation, commandes des scripts de répartition et de contrôle, règles de vigilance. |
| [1_1_corpus/annotation_rapport_controle.md](1_1_corpus/annotation_rapport_controle.md) | Gabarit de rapport de contrôle des annotations à remplir par lot, avec formule du taux de correction et exigence de double vérification. |
| [1_1_corpus/couvertures_synthetiques.md](1_1_corpus/couvertures_synthetiques.md) | Décrit le générateur de fausses pages de garde de mémoire : gabarits disponibles, normalisation des images, quatre classes YOLO et options de boîtes. |
| [1_1_corpus/dictionnaire_classes.md](1_1_corpus/dictionnaire_classes.md) | Définit les classes memoire, autre et incertain du manifeste, leur provenance synthétique et les règles d'étiquetage, avec les points restant à confirmer. |
| [1_1_corpus/etiquettes.md](1_1_corpus/etiquettes.md) | Dictionnaire d'étiquettes v1 du 16/12/2026 : colonnes ajoutées au manifest.csv, valeurs autorisées et règles de décision pour le type de document. |
| [1_1_corpus/etiquettes_utilisation.md](1_1_corpus/etiquettes_utilisation.md) | Explique pas à pas comment préparer, fusionner et vérifier les étiquettes du manifeste avec les scripts fournis, et rappelle les fichiers à ne pas publier. |
| [1_1_corpus/guide_annotation.md](1_1_corpus/guide_annotation.md) | Guide d'annotation YOLO des pages de garde : définition des quatre classes, règles de cadrage, cas particuliers et exemple d'export validé. |
| [1_1_corpus/manifeste.md](1_1_corpus/manifeste.md) | Décrit l'organisation du corpus MNEMIA, son arborescence et les scripts d'inventaire, de vérification et d'export du manifeste JSON. |
| [1_1_corpus/rapport_rendu_couvertures.md](1_1_corpus/rapport_rendu_couvertures.md) | Rapport daté sur le rendu des pages de garde de dix PDF pilotes : détection, qualité d'image, alertes, paramètres et blocages. |
| [1_1_corpus/lot_scanne_lisible.md](1_1_corpus/lot_scanne_lisible.md) | Définition de la lisibilité d'une page scannée, source des mesures, exécution du script de classement du lot et paramètres du prétraitement retenu. |
| [1_1_corpus/rapport_rendu_pages.md](1_1_corpus/rapport_rendu_pages.md) | Rapport de tâche sur le rendu de soixante PDF synthétiques en images rattachées aux document_id, avec contrôles, résultats et tests. |
| [1_1_corpus/regles_identifiants.md](1_1_corpus/regles_identifiants.md) | Règles de construction des document_id, gestion des doublons, nommage des fichiers dérivés, valeurs autorisées du manifeste et confidentialité. |
| [1_1_corpus/rendu_pages.md](1_1_corpus/rendu_pages.md) | Explique comment installer et lancer le script de rendu des PDF synthétiques en images, avec ses options et le format de pages_index.csv. |
| [1_1_corpus/verification_labels.md](1_1_corpus/verification_labels.md) | Mode d'emploi du script d'audit des labels du corpus synthétique : critères vérifiés, entrées attendues, exécution et détection des fuites entre splits. |
| [1_1_corpus/splits_dassi_procedure.md](1_1_corpus/splits_dassi_procedure.md) | Procédure de DASSI pour découper un nouveau corpus complet (entraînement, validation, test scellé) par groupes, avec l'outil `splits_dassi/generer_splits_mnemia.py`. |
| [1_1_corpus/splits_dassi_checklist.md](1_1_corpus/splits_dassi_checklist.md) | Liste de contrôle des splits et du scellement, à remplir à chaque découpage. |
| [1_1_corpus/identifiants_chaine.md](1_1_corpus/identifiants_chaine.md) | Format unique des identifiants (MNM-XXXXXX), plages réservées, lecteur commun du corpus et travaux alignés le 18/12. |
| [1_1_corpus/scans_synthetiques.md](1_1_corpus/scans_synthetiques.md) | Simulation de scans traçables à partir de PDF synthétiques : dégradations, rattachement aux identifiants, contrôle de lot. |
| [1_1_corpus/typologie.md](1_1_corpus/typologie.md) | Classe chaque fichier inventorié en numérique, scanné, mixte ou image, relève copies exactes, quasi-copies et défauts de lisibilité, et explique pourquoi la première page seule ne suffit pas. |
| [1_1_corpus/decoupage_reel.md](1_1_corpus/decoupage_reel.md) | Chaîne complète des vrais mémoires, du Drive au lot scellé : groupes, exclusions, tirage stratifié, contrôles anti-fuite, archive déterministe et son SHA-256. |
| [1_1_corpus/transcriptions.md](1_1_corpus/transcriptions.md) | Schéma des transcriptions de référence et génération de textes synthétiques reliés aux doc_id, avec les contrôles de cohérence. |
| [1_1_corpus/referentiel.md](1_1_corpus/referentiel.md) | Référentiel des labels et transcriptions des vraies couvertures (TSAGUE, J3 à J5) : contrôle, gel, export vers l'évaluation réelle. |
| [1_1_corpus/referentiel_dictionnaire.md](1_1_corpus/referentiel_dictionnaire.md) | Dictionnaire des colonnes du référentiel et règles de saisie. |
| [1_1_corpus/controle_transcriptions_natives.md](1_1_corpus/controle_transcriptions_natives.md) | Contrôle des transcriptions natives des vrais mémoires (FOUODJI, J2) : 162 PDF analysés, 30 ouverts à la main, construction du dossier privé. |
| [1_1_corpus/annotation_j2/](1_1_corpus/annotation_j2/) | Livrables J2 de l'annotation (lot60b) : compte rendu, fiche d'échantillon de contrôle, anomalies remontées au sous-axe 1.3, mode d'emploi des scripts, modèle de registre des lots. |
| [1_1_corpus/controle_anti_fuite.md](1_1_corpus/controle_anti_fuite.md) | Contrôle anti-fuite du découpage et du test scellé : règles vérifiées, fuite trouvée dans les caches le 18/12 et sa correction, résultat sur le corpus régénéré. |
| [1_1_corpus/audit_images_entree.md](1_1_corpus/audit_images_entree.md) | Audit des couvertures d'entrée du classifieur (flou, cadrage, format, valeurs atypiques) : règles, résultat du 18/12 et limites de l'estimateur d'inclinaison. |

## Sous-axe `1.2` : classification (`1_2_classification/`)

| Document | Contenu |
|---|---|
| [1_2_classification/branche_image_mobilenetv3.md](1_2_classification/branche_image_mobilenetv3.md) | Décrit la branche image MobileNetV3 qui calcule le score de couverture de mémoire : principe d'entraînement, choix du checkpoint, du seuil et fichiers produits. |
| [1_2_classification/normalisation_gru.md](1_2_classification/normalisation_gru.md) | Règles de normalisation conservatrice du texte d'entrée du GRU et contrôle anti-perte des mots discriminants. |
| [1_2_classification/index_classifieur.md](1_2_classification/index_classifieur.md) | Construction de l'index d'entrée du classifieur (doc_id, label, image, texte, empreinte). |
| [1_2_classification/rapport_index_classifieur.md](1_2_classification/rapport_index_classifieur.md) | Rapport de tâche du 17/12/2026 sur le manifeste et l'index du classifieur (chemins d'origine, avant restructuration). |
| [1_2_classification/rapport_pipeline_image.md](1_2_classification/rapport_pipeline_image.md) | Pipeline image pour MobileNetV3 : étapes, choix de 224 x 224 et de la normalisation ImageNet, mode stretch aligné sur l'entraînement, mesures sur le lot60b et limites. |
| [1_2_classification/validation_predictions.md](1_2_classification/validation_predictions.md) | Contrôle d'un `predictions.json` de classification : schéma, règles du cahier des charges non encodées dans le schéma, appariement par `doc_id`. |
| [1_2_classification/fusion_calibree.md](1_2_classification/fusion_calibree.md) | Fusion calibrée MobileNetV3 + GRU : calibration de Platt hors pli, poids par perte logarithmique, seuils de fusion et de repli, résultat du 18/12 (poids de l'image nul). |
| [1_2_classification/pilotage_fusion_validation.md](1_2_classification/pilotage_fusion_validation.md) | Contrôle indépendant de la fusion sur la validation (EVENGUE, J2) : calibration, seuil sous rappel de réglage, configuration figée par SHA-256 appliquée par la recette O1. |
| [1_2_classification/rapport_classification.md](1_2_classification/rapport_classification.md) | Rapport de classification hors pli : rappel, précision, matrices de confusion par configuration et par type de PDF, analyse des erreurs. |
| [1_2_classification/branche_gru.md](1_2_classification/branche_gru.md) | Branche texte GRU : chaîne du texte au score, entraînement v0.6.0 sur l'entraînement du développement, résultats de validation, empreintes des poids hors dépôt. |
| [1_2_classification/robustesse_texte.md](1_2_classification/robustesse_texte.md) | Robustesse du nettoyage et de la tokenisation (défauts corrigés le 18/12) et stabilité du score GRU sous bruit d'OCR, mots supprimés et texte tronqué. |
| [1_2_classification/controle_transcriptions.md](1_2_classification/controle_transcriptions.md) | Contrôle des transcriptions d'entrée du GRU contre la vérité du générateur : règles, résultat sur les 490 documents, cas MNM-000400 (page de garde perdue en psm 3), échantillon de relecture. |
| [1_2_classification/variantes_image.md](1_2_classification/variantes_image.md) | Comparaison de six variantes de prétraitement et d'augmentation pour MobileNetV3 sur cinq plis : la standardisation par image plus l'augmentation atteignent la ligne de base sur pixels. |
| [1_2_classification/augmentation_aelle.md](1_2_classification/augmentation_aelle.md) | Comparaison de trois augmentations d'image (backbone ImageNet gelé, un pli de validation) par TCHATCHOUANG, PR #55. |

## Sous-axe `1.3` : détection (`1_3_detection/`)

| Document | Contenu |
|---|---|
| [1_3_detection/controle_coherence_ids.md](1_3_detection/controle_coherence_ids.md) | Mode d'emploi du contrôle de cohérence des doc_id (dataset de détection, extraction et catalogue) et de l'inventaire final avec SHA-256, avec ses limites. |
| [1_3_detection/annotation_boites.md](1_3_detection/annotation_boites.md) | Explique où trouver les classes YOLO figées, le vérificateur d'export et l'exemple synthétique pour annoter les champs des pages de garde. |
| [1_3_detection/lot_temoin.md](1_3_detection/lot_temoin.md) | Présente le lot témoin de cinq pages de garde fictives annotées : contenu des dossiers, classes, format des lignes et règles d'annotation. |
| [1_3_detection/protocole_annotation_boites.md](1_3_detection/protocole_annotation_boites.md) | Règles d'annotation des pages de garde en version 1.1 : classes figées et leur source unique, une boîte par classe, règles de coordonnées YOLO, nommage des fichiers et contrôle d'export. |
| [1_3_detection/controle_lot01.md](1_3_detection/controle_lot01.md) | Résultat du contrôle de format du lot d'annotation LOT01 du 17/12 et contrôle à refaire avec la règle outillée. |
| [1_3_detection/controle_decoupages_detection.md](1_3_detection/controle_decoupages_detection.md) | Contrôle du jeu de détection YOLO : parties disjointes, absence de document du test, doublons, étiquettes, et gel de la configuration par empreintes. |
| [1_3_detection/controle_coherence_images_labels.md](1_3_detection/controle_coherence_images_labels.md) | Contrôle de cohérence des images et des labels YOLO (MENEHENOUE, J3) : appariement, dimensions, orientation, identifiants, accord avec le manifeste. |
| [1_3_detection/correspondance_zones_champs.md](1_3_detection/correspondance_zones_champs.md) | Table entre les quatre zones détectées et les champs de métadonnées, règle du champ vide et contrôle des noms de classes des datasets. |
| [1_3_detection/yolo.md](1_3_detection/yolo.md) | Mode d'emploi de la chaîne YOLOv8n : conversion du contrat, entraînement, prédiction, mAP et repli. |
| [1_3_detection/yolov8n_v1_vraies_pages.md](1_3_detection/yolov8n_v1_vraies_pages.md) | YOLOv8n entraîné sur les annotations V1 (TCHAKOENG) : réglages, résultats, limites du jeu, empreinte des poids. |
| [1_3_detection/yolov8n_synthetique_tchatchouang.md](1_3_detection/yolov8n_synthetique_tchatchouang.md) | YOLOv8n sur pages synthétiques (TCHATCHOUANG) : démarche, résultats, mesure et diagnostic sur 32 vraies pages. |
| [1_3_detection/comparaison_poids_yolo.md](1_3_detection/comparaison_poids_yolo.md) | Heuristique et deux jeux de poids YOLOv8n comparés d'un domaine à l'autre ; mesure qui manque. |
| [1_3_detection/annotations_v1_gel.md](1_3_detection/annotations_v1_gel.md) | Gel des annotations V1 : effectifs par zone et empreinte. |
| [1_3_detection/pretraitement_yolo.md](1_3_detection/pretraitement_yolo.md) | Variantes photométriques de prétraitement pour YOLOv8n (NOUMEDEM, J3) et protocole de comparaison. |
| [1_3_detection/evaluation_zones_yolo.md](1_3_detection/evaluation_zones_yolo.md) | Grille par classe de la détection et seuils de confiance (EVENGUE, J3) : précision, rappel, F1, AP@0,5 par classe pour l'heuristique et YOLOv8n. |
| [1_3_detection/predictions_detection.md](1_3_detection/predictions_detection.md) | Assemblage et validation d'un `predictions.json` de détection au contrat : sources acceptées, appariement au manifeste de la chaîne, jeu attendu lu dans le découpage. |
| [1_3_detection/predictions_detection_guide.md](1_3_detection/predictions_detection_guide.md) | Guide détaillé de l'assemblage des prédictions de détection (BEBEY) : trois formats d'entrée, contrôles, options. |
| [1_3_detection/environnement_yolo.md](1_3_detection/environnement_yolo.md) | Entraînement reproductible de YOLOv8n : installation, lancement, journal, points de contrôle, reprise et essai de fumée. |
| [1_3_detection/colab_yolo.md](1_3_detection/colab_yolo.md) | Entraînement de YOLOv8n sur Colab, pas à pas. |
| [1_3_detection/guide_annotation_zones.md](1_3_detection/guide_annotation_zones.md) | Règles de tracé des quatre zones pour la détection. |
| [1_3_detection/fiche_modele_detecteur.md](1_3_detection/fiche_modele_detecteur.md) | Fiche modèle du détecteur YOLOv8n. |
| [1_3_detection/repli_detection.md](1_3_detection/repli_detection.md) | Décision de la porte G3 (repli ou non) avec les mesures. |

## Sous-axe `1.4` : OCR et extraction (`1_4_extraction/`)

| Document | Contenu |
|---|---|
| [1_4_extraction/ocr_archivage.md](1_4_extraction/ocr_archivage.md) | Guide du module OCR du sous-axe `1.4` : prérequis Tesseract, rôle de chaque fichier, configuration, utilisation et mesures d'erreur de lecture. |
| [1_4_extraction/benchmark_ocr.md](1_4_extraction/benchmark_ocr.md) | Protocole du benchmark du temps CPU de Tesseract et d'EasyOCR, champs du fichier produit et lien avec la mesure O5. |
| [1_4_extraction/crops_natifs.md](1_4_extraction/crops_natifs.md) | Effet d'une boîte imparfaite sur le texte natif lu (FOUODJI, J3) : boîtes simulées et boîtes du détecteur, 108 zones. |
| [1_4_extraction/benchmark_ocr.md](1_4_extraction/benchmark_ocr.md) | Benchmark du temps CPU de Tesseract et d'EasyOCR (NGETCHOU) : protocole et mesure du 21/12. |
| [1_4_extraction/compte_rendu_1_4_benchmark_ocr.md](1_4_extraction/compte_rendu_1_4_benchmark_ocr.md) | Compte rendu de la tâche 1.4 par NGETCHOU. |
| [1_4_extraction/crops_et_pretraitement_ocr.md](1_4_extraction/crops_et_pretraitement_ocr.md) | Découpe des zones et prétraitement avant OCR (NOUMEDEM, J4) : décisions prises, chiffres et sources. |
| [1_4_extraction/controle_ingestion.md](1_4_extraction/controle_ingestion.md) | Contrôle de l'extraction native et de l'ingestion des vrais mémoires (MENEHENOUE, J4 et J5) : statuts de page, types de document, rendu. |
| [1_4_extraction/export_catalogue.md](1_4_extraction/export_catalogue.md) | Assemblage de `extraction.json` et export de `catalogue.csv` (BEBEY) : contrôles, règles de fusion, commandes. |
| [1_4_extraction/rapport_exactitude_o3.md](1_4_extraction/rapport_exactitude_o3.md) | Rapport d'exactitude O3 par champ et par catégorie d'erreur (EVENGUE, J4), sur l'égalité exacte de la chaîne. |
| [1_4_extraction/rapport_preparation_ocr_jour1.md](1_4_extraction/rapport_preparation_ocr_jour1.md) | Rapport daté du 16/12/2026 sur la préparation OCR du lot synthétique lot60b : cohérence du lot et exploitabilité prévue, sans OCR lancé. |
| [1_4_extraction/rapport_typologie_texte_natif.pdf](1_4_extraction/rapport_typologie_texte_natif.pdf) | Rapport du 17/12/2026 : typologie du texte natif des PDF (natif ou scan), règles de routage natif / OCR et protocole de mesure de l'exactitude des champs. |
