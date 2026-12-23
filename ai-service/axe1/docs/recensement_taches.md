# Recensement des tâches du pipeline complet

État au 22 décembre 2026, après l'intégration des travaux en attente (PR #67, #72, #73, #75, #87 à #93 et branche `axe1/1.5-tankeu-pipeline-vrais-memoires`). Le pipeline est décrit dans [pipeline_vrais_memoires.md](pipeline_vrais_memoires.md).

Lecture : **fait** = code dans le dépôt et mesure ou test qui le prouve ; **corrigé** = tâche qui existait mais ne fonctionnait pas ou donnait un résultat faux sur de vraies pages ; **ajouté** = tâche absente avant ce jour ; **reste** = voir la dernière section.

## 1. Tâches nécessaires, étape par étape

### 1.1 Corpus et données réelles

| Tâche | Auteurs | État | Preuve |
|---|---|---|---|
| Corpus synthétique, doublons, découpage, test scellé | LINAMOU, DASSI | fait | 572 documents, 490 en développement, anti-fuite VALIDE |
| Rescellement et empreinte publiée | LINAMOU | fait | D13 |
| Manifeste, identifiants uniques `MNM-` | HALIMATOU, BEBEY, TANKEU SEMA | fait | tests du manifeste, registre privé des documents réels |
| Typologie natif ou scan | KWARISSA, FOUODJI, HALIMATOU | fait | `controle_natifs.py`, 7 tests |
| Contrôle visuel des couvertures | NOUMEDEM | fait | 490 couvertures, 0 anomalie |
| Inventaire des vrais mémoires, partage par mémoire | LINAMOU | fait sur 132 documents | agrégats dans `resultats/donnees_reelles/` |
| Dépôt type et contrôle des transcriptions natives | FOUODJI | fait | PR #67 |
| Référentiel des labels et transcriptions réels | TSAGUE | outil fait, contenu à remplir | 13 tests, reste R3 |
| Gel des annotations de zones V1 | TCHAKOENG | fait, jeu à assainir | 182 pages, 721 boîtes, reste R1 |
| Annotation de 32 vraies pages, resserrage des boîtes | TCHATCHOUANG | fait | PR #93, pages sur son Drive privé |
| Double annotation de LOT01, relecture de 48 transcriptions | KONO | reste | R7 |

### 1.2 Classification

| Tâche | Auteurs | État | Preuve |
|---|---|---|---|
| Branche texte GRU | KPOUMIE, LINAMOU | fait | AUC 1,000 sur le synthétique |
| Branche image MobileNetV3 | NOUMEDEM, TCHATCHOUANG, LINAMOU | fait | transfert ImageNet, AUC 0,890 (D16) |
| Fusion, seuils, repli par modalité | EVENGUE, DJONTU | fait | v1.0.0 publiée |
| Rappel sur les vrais mémoires (O1 réel) | | reste | R4 |

### 1.3 Détection des zones

| Tâche | Auteurs | État | Preuve |
|---|---|---|---|
| Classes, format YOLO, contrôles d'export | TCHAKOENG, TCHATCHOUANG, MENEHENOUE | fait | 226 images, 904 boîtes, 0 erreur |
| Géométrie des boîtes | KWARISSA (prévu) | **ajouté** | 904 boîtes, 0 anomalie, `geometrie_boites.json` |
| Galerie des faux positifs et faux négatifs | MATOUKAM (prévu) | **ajouté** | 6 erreurs sur 45 couvertures, images écrites hors du dépôt |
| Heuristique de mise en page | LINAMOU | fait | mAP@0,5 0,974 en validation |
| Règles des vraies couvertures | TANKEU SEMA | **ajouté** | D19, 20 tests |
| YOLOv8n sur synthétique | LINAMOU, DJONTU, TCHATCHOUANG | fait | 0,074 sur 32 vraies pages |
| YOLOv8n sur vraies pages | TCHAKOENG | fait | mAP@0,5 0,969, 27 pages dont 17 vraies |
| YOLO branché dans la chaîne | TANKEU SEMA | **corrigé** | taille d'image propre au modèle, poids privés contrôlés, arbitrage (D20) |
| Diagnostic d'un détecteur sur des pages annotées | TCHATCHOUANG, TANKEU SEMA | **ajouté** | `diagnostic_zones.py` |
| Comparaison des détecteurs sur les mêmes vraies pages | | reste | R2 |

### 1.4 OCR et extraction

| Tâche | Auteurs | État | Preuve |
|---|---|---|---|
| Choix du moteur, benchmark CPU | LINAMOU, NGETCHOU | fait | Tesseract 0,46 s, EasyOCR 2,69 s par page sur les zones |
| Prétraitement, orientation, marge | LINAMOU, NOUMEDEM | fait | D3, D7, D17 |
| Tests des crops natifs | FOUODJI | fait | 106 crops justes sur 108 |
| Contrôle de l'encre, texte clair sur fond sombre | NOUMEDEM, TANKEU SEMA | **ajouté** à la chaîne | `qualite_crops.py` |
| Encadrants sur deux colonnes, fonctions, matricules | TANKEU SEMA | **corrigé** | `normalisation_reelle.py`, 14 cas de test |
| Année coupée par l'OCR, thème avec son libellé | TANKEU SEMA | **corrigé** | mêmes tests |
| Export et contrôle du catalogue | BEBEY | fait, **branché** dans la chaîne | 49 tests |
| Contrôle de l'ingestion des vrais PDF | MENEHENOUE | outil **corrigé**, mesure réelle à lancer | 120 PDF synthétiques, reste R5 |

### 1.5 Intégration, recette, livraison

| Tâche | Auteurs | État | Preuve |
|---|---|---|---|
| Commande unique depuis un clone neuf | LINAMOU | fait | v1.0.0 |
| Images JPG et PNG en entrée | TANKEU SEMA | **ajouté** | `commun/images.py` |
| Champ non trouvé envoyé en vérification humaine | TANKEU SEMA | **corrigé** | il passait inaperçu |
| Version v1.1.0 candidate | TANKEU SEMA | **ajouté** | 0,976 de champs exacts, 0,31 s par page |
| Inscription d'une version publiée au registre | TANKEU SEMA | **ajouté** | sans elle, le test scellé ne pouvait pas s'ouvrir sur v1.0.0 depuis un clone neuf |
| Référence de recette | DASSI, TANKEU SEMA | **corrigé** | visait v0.5.0, vise v1.0.0 |
| Évaluation sur vrais mémoires | LINAMOU, TANKEU SEMA | **corrigé** | une année « 2023-2024 » était toujours comptée fausse (D21) |
| Mesure du temps (O5) | LINAMOU | fait | 0,31 à 0,38 s par page |
| Ouverture du test scellé (O1, O2, O3, O5) | | reste | R6 |

## 2. Tâches restantes, au nom de TANKEU SEMA Aurélien

Chacune demande une donnée privée, une décision ou un travail humain : aucune ne se règle par du code seul. Ordre conseillé.

| N° | Tâche | Ce qu'il faut | Comment savoir que c'est fini |
|---|---|---|---|
| R1 | Assainir le jeu V1 de TCHAKOENG : renuméroter les vraies pages dans la plage 400001 à 499999 et les fictives dans 200001 à 299999, séparer les deux, lister les vrais documents utilisés | son export YOLO et le registre privé | `verifier_coherence.py detection` sans erreur ; AP donnée sur les 17 vraies pages seules |
| R2 | Comparer v1.0.0, v1.1.0 et les deux YOLO sur les 32 pages de TCHATCHOUANG, après retrait des documents de R1 | les 32 pages et `diagnostic_zones` | un tableau mAP et diagnostic sur les mêmes pages |
| R3 | Remplir puis geler le référentiel des vraies couvertures, partie développement | feuille de TSAGUE, deux annotateurs | `controle_referentiel figer` accepte le fichier |
| R4 | Faire relire par une personne les 60 transcriptions de la première mesure réelle, puis relancer `comparer_versions` | v1.0.0, v1.1.0 et v1.2.0 mesurées le 22 décembre (D23) ; reste la relecture | bilan sans la mention « relecture humaine à faire » |
| R5 | Lancer le contrôle d'ingestion sur les vrais PDF | dossier privé, `controle_ingestion.py` | bilan agrégé publié, échecs expliqués |
| R6 | Ouvrir le test scellé une fois sur v1.0.0 | autorisation de LINAMOU reçue le 22 décembre (D22), répétition générale réussie ; il manque l'archive chiffrée `766953742b…` et son mot de passe | `reference_recette controler` rend PRET, puis `test_scelle_resultats.json` et `catalogue_test_scelle.csv` existent |
| R7 | Terminer la double annotation de LOT01 et la relecture des 48 transcriptions | deux relecteurs | colonnes `relu_par` et `accord` remplies |
| R8 | Confirmer v1.2.0, version principale depuis D26 | relecture R4 et approbation de la pull request par un autre membre | pull request fusionnée, bilan R4 sans réserve |
| R9 | Chiffrer l'archive scellée et remettre le mot de passe à l'enseignante | détenteur de l'archive (LINAMOU), `chiffrer_scelle.py` | archive chiffrée déposée, clair supprimé |
| R10 | Choisir la diffusion des poids YOLO | accord sur les vraies pages, licence AGPL-3.0 | décision au journal |
| R11 | Évaluer le lot scellé réel, une fois | R1, R4, R8, autorisation nominative | `evaluation_scelle_*.json` |
| R12 | Obtenir la confirmation écrite pour les vrais mémoires (Colab, assistant IA, conservation) | enseignante, chef de département | référence du courriel dans le protocole |
| R13 | Reporter les résultats de R4 et R6 dans le rapport, poser l'étiquette v1.0 | R4, R6 | rapport régénéré, étiquette sur `main` |
| R14 | Brancher le pipeline sur l'import du backend : aujourd'hui l'import valide le PDF et crée une fiche « à vérifier », sans extraction | accord avec l'axe 2 | un PDF importé donne une fiche préremplie |
| R15 | Déclarer l'usage de l'IA et vérifier l'attribution des commits | consigne de l'enseignante, relecture par chaque membre | déclaration jointe au rapport |
| R16 | Compléter le Drive : 149 des 334 PDF de l'index n'y sont pas ; restreindre aussi le partage « toute personne ayant le lien » | LINAMOU, propriétaire du Drive | inventaire complet, lot scellé réel figé et son empreinte publiée |

## 3. Points de vigilance

1. La chaîne complète est mesurée sur 60 vrais mémoires depuis le 22 décembre (D23). Les autres mesures réelles sont : la lecture OCR de 63 photos de couvertures, sans la chaîne (LINAMOU), 32 pages (TCHATCHOUANG), 27 pages dont 17 vraies (TCHAKOENG).
2. Un document qui a servi à entraîner YOLO ne doit pas entrer dans le lot scellé réel. R1 passe donc avant R11.
3. Les poids YOLO appris sur de vraies pages restent dans le dossier privé.
