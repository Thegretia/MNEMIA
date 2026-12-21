**PROJET MNEMIA · SOUS-AXE 1.3**

Détection des quatre zones bibliographiques d'une page de garde avec
YOLOv8n

*Documentation technique de la démarche, des expériences et des
résultats*

| **Élément**     | **Information**                                                                                                                                                                                                           |
|-----------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| Auteure         | TCHATCHOUANG Aelle, Master 1 SDIA, ENSPD                                                                                                                                                                                  |
| Version         | Version du 20 décembre 2026 (échéance : 20 décembre 2026, 20 h)                                                                                                                                                           |
| Statut          | Phase sur pages synthétiques terminée ; première mesure sur 32 vraies pages réalisée : **résultat faible** (mAP@0,5 = 0,074, sections 8.5 et 8.6) ; expérience 2 avec de vraies pages décidée, à compléter (section 10.6) |
| Accompagnement  | Démarche réalisée avec l'aide d'un assistant d'IA (Claude) comme tuteur. Toutes les mesures présentées proviennent d'expériences exécutées par l'auteure.                                                                 |
| Confidentialité | Aucun travail publié sur GitHub. Poids, journaux et données restent sur Google Drive. Aucune vraie page ni aucun nom dans ce document.                                                                                    |

# 1. Objectif et critère de réussite

Le sous-axe 1.3 du projet MNEMIA doit **localiser quatre zones** sur la
page de garde d'un mémoire : le titre ou thème, les auteurs, les
encadrants et l'année. Une fois localisées, ces zones sont lues par un
OCR (sous-axe 1.4) pour remplir la fiche du mémoire.

Le modèle retenu est **YOLOv8n**, un détecteur d'objets très léger. Le
critère de réussite fixé est un **mAP@0,5 supérieur ou égal à 0,40 sur
le jeu de validation**. Si ce résultat n'était pas atteint, il faudrait
documenter les difficultés et proposer une solution de remplacement
justifiée.

Règles de travail appliquées : démarche reprise depuis zéro, mesures
issues uniquement de nos propres expériences, test réservé à une mesure
finale unique, aucun réglage d'après le test, aucune annotation
inventée.

# 2. Notions de base

Ce petit glossaire explique les mots utilisés dans la suite du document.

| **Terme**                      | **Explication simple**                                                                                                                                                                                                                |
|--------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| YOLO                           | Famille de modèles qui regardent l'image une seule fois et proposent directement des rectangles accompagnés d'une classe. Dans YOLOv8n, le « n » signifie « nano » : c'est la plus petite et la plus rapide des versions.             |
| Boîte englobante               | Rectangle tracé autour d'une zone. Au format YOLO, il est donné par son centre (xc, yc), sa largeur w et sa hauteur h, exprimés entre 0 et 1 par rapport à la taille de la page.                                                      |
| Annotation                     | Vérité de référence donnée au modèle : pour chaque zone, sa classe et son rectangle.                                                                                                                                                  |
| Classe                         | Catégorie d'une zone. Ici : theme, auteurs, encadrants, annee.                                                                                                                                                                        |
| Jeu de données                 | Ensemble d'images accompagnées de leurs annotations, séparé en entraînement, validation et test.                                                                                                                                      |
| Entraînement, validation, test | Entraînement : images sur lesquelles le modèle apprend. Validation : images, jamais apprises, qui servent à suivre les progrès et choisir la meilleure sauvegarde. Test : images mises de côté, ouvertes une seule fois à la fin.     |
| Époque                         | Un passage complet du modèle sur toutes les images d'entraînement.                                                                                                                                                                    |
| Loss (perte)                   | Nombre qui mesure l'erreur du modèle pendant l'apprentissage ; plus il baisse, mieux le modèle apprend. YOLO en affiche trois : box_loss (placement des rectangles), cls_loss (choix de la classe), dfl_loss (réglage fin des bords). |
| Précision                      | Parmi les rectangles proposés par le modèle, part de ceux qui sont corrects.                                                                                                                                                          |
| Rappel                         | Parmi les vraies zones, part de celles que le modèle a retrouvées.                                                                                                                                                                    |
| IoU                            | Mesure du recouvrement entre un rectangle prédit et le vrai rectangle (0 : aucun recouvrement, 1 : identiques).                                                                                                                       |
| mAP@0,5                        | Note globale de la détection : un rectangle est jugé correct s'il recouvre au moins 50 % de la vraie zone. Moyenne sur les classes, entre 0 et 1.                                                                                     |
| mAP@0,5:0,95                   | Même note, moyennée sur des seuils de recouvrement de 50 % à 95 % : elle juge la précision des bords.                                                                                                                                 |
| Checkpoint                     | Sauvegarde du modèle à un moment donné. best.pt est celle de la meilleure époque sur la validation ; last.pt celle de la dernière époque.                                                                                             |
| SHA-256                        | Empreinte numérique d'un fichier : elle permet de vérifier qu'il n'a pas changé.                                                                                                                                                      |

# 3. Classes retenues

Les quatre classes sont figées dans cet ordre, qui ne doit jamais être
renuméroté.

| **N°** | **Nom**    | **Zone à encadrer** | **Règles d'annotation**                                                                       |
|--------|------------|---------------------|-----------------------------------------------------------------------------------------------|
| 0      | theme      | Titre du mémoire    | Valeur seule, sans l'étiquette (« Thème : »).                                                 |
| 1      | auteurs    | Noms des auteurs    | Un seul rectangle, même s'il y a plusieurs noms.                                              |
| 2      | encadrants | Noms des encadrants | Un seul rectangle ; aucun rectangle si la zone est absente (environ 15 % des pages générées). |
| 3      | annee      | Année académique    | Valeur seule, par exemple 2024-2025.                                                          |

**Choix du nom.** La consigne parle de « titre ou thème ». La classe 0
s'appelle theme, comme dans la liste des zones THEME, AUTEURS,
ENCADRANTS, ANNEE du projet.

**Vérification de compatibilité avec le dépôt de l'équipe**
(consultation en lecture seule, le 19 décembre 2026). Les classes du
contrat de l'équipe sont THEME, AUTEURS, ENCADRANTS, ANNEE, dans le même
ordre (classe 0 à 3) : l'ordre est donc compatible avec le nôtre. Deux
différences sont à connaître : le contrat JSON écrit les noms en
majuscules et décrit les boîtes en pixels (x0, y0, x1, y1), alors que
notre format YOLO est normalisé (xc, yc, w, h) ; une conversion sera
donc nécessaire à l'intégration. Le dépôt contient aussi, à un endroit,
une liste en minuscules où la classe 0 s'appelle titre : le point reste
à trancher avec l'équipe, la classe 0 désignant la même zone.

# 4. Constitution du jeu de données

## 4.1 Choix : des pages synthétiques

Annoter à la main des centaines de pages ne tenait pas dans le temps
disponible. Les pages d'entraînement ont donc été **fabriquées par un
générateur** (generateur_pages.py) qui dessine des pages de garde
fictives et connaît la position exacte des quatre zones : les rectangles
sont exacts et gratuits. Cette méthode a un défaut connu : un jeu
fabriqué est plus facile qu'un jeu réel (voir les limites, section 12).

## 4.2 Le générateur

- **Six mises en page** : centre_classique, gauche, deux_colonnes,
  annee_en_haut (entraînement et validation) ; droite_bas et theme_bas,
  **réservées au test interne**, jamais vues à l'entraînement.

- **Défauts réalistes** : légère rotation (jusqu'à 2,5°), flou, bruit,
  ombre, niveaux de gris. Les rectangles sont recalculés après la
  rotation.

- **Éléments parasites non annotés** (logo gris, « Soutenu le… »,
  en-têtes) pour que le modèle apprenne à ne pas tout encadrer.

- **Reproductibilité** : chaque page a sa graine (1 000 000 + i pour
  l'entraînement, 2 000 000 + i pour la validation, 3 000 000 + i pour
  le test interne) ; la même graine redonne la même page.

## 4.3 Répartition

| **Groupe**   | **Pages** | **Mises en page**                                                   | **theme** | **auteurs** | **encadrants** | **annee** |
|--------------|-----------|---------------------------------------------------------------------|-----------|-------------|----------------|-----------|
| train        | 200       | centre_classique, gauche, deux_colonnes, annee_en_haut (50 chacune) | 200       | 200         | 172            | 200       |
| val          | 50        | les mêmes quatre (13, 13, 12, 12)                                   | 50        | 50          | 42             | 50        |
| test_interne | 50        | droite_bas (25) et theme_bas (25)                                   | 50        | 50          | 41             | 50        |

Aucune mise en page n'est commune entre l'entraînement et le test
interne, et les 300 graines sont toutes différentes. La validation
partage les mises en page de l'entraînement : seuls les textes changent.

## 4.4 Contrôles de qualité

- Contrôle automatique du générateur : 461 boîtes vérifiées, **0** texte
  dépassant de sa boîte.

- Contrôle du format YOLO sur les trois groupes : **0 erreur** (une
  image = un fichier d'annotation, classes valides, boîtes dans la page,
  une seule boîte par classe).

- Contrôle visuel d'un aperçu de 8 pages, puis de 16 pages de validation
  : chaque rectangle contient la valeur sans son étiquette.

## 4.5 Format YOLO

Le jeu est rangé en dossiers images/ et labels/, avec un fichier texte
par image. Chaque ligne d'un fichier décrit une zone : **classe xc yc w
h**, les quatre derniers nombres étant normalisés entre 0 et 1. Le
fichier data.yaml indique le chemin du jeu, les trois groupes et les
noms des classes dans l'ordre fixé (0 theme, 1 auteurs, 2 encadrants, 3
annee). Les images sont des JPEG (qualité 90).

# 5. Environnement

| **Élément**               | **Valeur constatée**                                                         |
|---------------------------|------------------------------------------------------------------------------|
| Plateforme d'entraînement | Google Colab                                                                 |
| GPU                       | Tesla T4 (14 913 MiB)                                                        |
| Python                    | 3.13.18                                                                      |
| PyTorch                   | 2.14.1+cu130                                                                 |
| Ultralytics               | 8.4.239                                                                      |
| Stockage                  | Google Drive (dossier mnemia_detection_aelle)                                |
| Poste local               | Windows, PowerShell, Python 3.12, sans GPU (non utilisé pour l'entraînement) |

# 6. Modèle et paramètres

Le point de départ est **yolov8n.pt**, pré-entraîné sur le jeu COCO
(objets courants). Repartir d'un modèle qui sait déjà « voir » permet
d'apprendre plus vite avec peu d'images. Sa tête de détection a été
adaptée à nos quatre classes : le modèle compte 129 couches et 3 011 628
paramètres, pour 8,2 GFLOPs.

Un **test technique de 2 époques** a d'abord vérifié la chaîne complète
(GPU, lecture des données, écriture sur le Drive) en 21 secondes. Ses
métriques n'ont aucune valeur de résultat.

## Expérience 1 (référence)

La référence est volontairement simple : très peu de changements par
rapport aux réglages par défaut, pour pouvoir y comparer d'éventuelles
améliorations.

| **Paramètre**       | **Valeur**                   | **Rôle**                                                                                                                                    |
|---------------------|------------------------------|---------------------------------------------------------------------------------------------------------------------------------------------|
| model               | yolov8n.pt                   | Modèle de départ (nano, pré-entraîné COCO).                                                                                                 |
| data                | data.yaml                    | Emplacement des images et classes.                                                                                                          |
| epochs              | 100                          | Nombre maximal de passages sur les images d'entraînement.                                                                                   |
| patience            | 20                           | Arrêt anticipé si la validation ne progresse plus pendant 20 époques.                                                                       |
| imgsz               | 640                          | Taille de redimensionnement des images (plus grand côté, en pixels).                                                                        |
| batch               | 16                           | Nombre d'images traitées ensemble avant chaque correction.                                                                                  |
| device              | 0                            | Utilisation du GPU.                                                                                                                         |
| workers             | 2                            | Processus qui préparent les images pendant que le GPU calcule.                                                                              |
| seed, deterministic | 42, True                     | Graine du hasard et calculs reproductibles.                                                                                                 |
| fliplr              | 0,0                          | Pas de retournement miroir : un texte à l'envers n'existe pas sur une vraie page.                                                           |
| optimizer           | auto                         | Choisi par Ultralytics : AdamW, taux d'apprentissage initial 0,00125.                                                                       |
| Autres              | Valeurs par défaut (8.4.239) | Dont mosaïque 1,0 coupée sur les 10 dernières époques, scale 0,5, translate 0,1, hsv_h 0,015, hsv_s 0,7, hsv_v 0,4, erasing 0,4, degrees 0. |

# 7. Déroulement de l'entraînement

- **100 époques** réalisées sur 100 maximum ; aucun arrêt anticipé.

- La session Colab s'est interrompue **après l'époque 40** ;
  l'entraînement a été repris (option resume) à partir de la dernière
  sauvegarde et mené à son terme.

- **Durée totale de calcul : 472 s**. La colonne time de results.csv
  repart à zéro après une reprise : la durée a été recalculée en
  additionnant les deux segments.

- **Meilleure époque : 90** (critère d'Ultralytics : 10 % du mAP@0,5 et
  90 % du mAP@0,5:0,95 sur la validation).

- Courbes : les erreurs d'entraînement et de validation baissent
  ensemble et sont proches à la fin (box_loss environ 0,3 des deux
  côtés) ; précision, rappel et mAP@0,5 atteignent leur maximum avant
  l'époque 20 ; le mAP@0,5:0,95 progresse plus lentement jusqu'à environ
  0,95. Un pic de val/cls_loss apparaît dans les premières époques, puis
  disparaît.

# 8. Résultats

## 8.1 Validation (50 pages, 192 zones)

Mesure de best.pt, relancée à part en précision normale (split val,
imgsz 640, batch 16).

| **Classe** | **Précision** | **Rappel** | **mAP@0,5** | **mAP@0,5:0,95** |
|------------|---------------|------------|-------------|------------------|
| Toutes     | 0,997         | 1,000      | 1,000       | 0,963            |
| theme      | 0,999         | 1,000      | 1,000       | 0,948            |
| auteurs    | 0,997         | 1,000      | 1,000       | 0,967            |
| encadrants | 0,996         | 1,000      | 1,000       | 0,969            |
| annee      | 0,996         | 1,000      | 1,000       | 0,967            |

**Écart de 0,952 à 0,963.** La mesure faite automatiquement en fin
d'entraînement donne 0,952 pour le mAP@0,5:0,95. Nous avons testé
l'hypothèse d'une influence de la taille des lots : les tailles 16, 32
et 50 donnent toutes 0,9629, l'hypothèse est donc écartée. En
demi-précision (calculs sur 16 bits), la mesure donne 0,9531, très
proche des 0,952 de l'entraînement ; la mesure retenue est celle en
précision normale (0,963), reproductible. Le mAP@0,5 vaut 1,000 dans
tous les cas.

## 8.2 Test interne (50 pages, 191 zones, mises en page jamais vues)

Ouverture **unique**, avec les poids exp1_reference_best.pt (SHA-256
indiqué en section 9), sans aucun réglage ultérieur. Résultat enregistré
dans docs/resultats_test_interne.json.

| **Classe** | **Précision** | **Rappel** | **mAP@0,5** | **mAP@0,5:0,95** |
|------------|---------------|------------|-------------|------------------|
| Toutes     | 0,952         | 0,933      | 0,980       | 0,937            |
| theme      | 0,908         | 1,000      | 0,987       | 0,901            |
| auteurs    | 1,000         | 0,831      | 0,983       | 0,951            |
| encadrants | 0,900         | 0,951      | 0,951       | 0,911            |
| annee      | 1,000         | 0,950      | 1,000       | 0,986            |

Ultralytics calcule précision et rappel à un seuil de confiance qu'il
choisit lui-même, ce qui explique qu'une classe puisse avoir un mAP@0,5
élevé (auteurs : 0,983) avec un rappel plus bas (0,831, soit environ 8 à
9 zones sur 50 non retrouvées à ce seuil).

## 8.3 Lecture visuelle des prédictions

Sur 16 pages de validation inspectées, les rectangles de theme entourent
le titre en entier, ceux d'auteurs et d'annee couvrent bien les valeurs
sans l'étiquette, et le modèle n'a pas inventé d'encadrants sur la page
qui n'en comporte pas. Les étiquettes qui se chevauchent à l'affichage
sur les mises en page à deux colonnes viennent de rectangles voisins,
pas d'une erreur du modèle. Cette inspection porte sur un petit
échantillon et ne remplace pas les métriques.

## 8.4 Ce que ces résultats disent, et ce qu'ils ne disent pas

- **Ils disent** que le critère (mAP@0,5 ≥ 0,40) est atteint avec une
  grande marge sur la validation (1,000) et sur le test interne (0,980),
  et que le modèle a appris à repérer les zones plutôt qu'à reconnaître
  quatre gabarits.

- **Ils ne disent pas** que le modèle fonctionne sur de vrais mémoires :
  la validation reprend les mises en page de l'entraînement, et le test
  interne sort du même générateur (mêmes polices, même style de bruit,
  textes fictifs). La mesure sur de vraies pages (8.5) montre d'ailleurs
  que ce n'est pas le cas.

- Avec 41 à 50 zones par classe, une zone manquée change le rappel de 2
  points : de petits écarts entre classes ne sont pas interprétables.

## 8.5 Mesure sur de vraies pages (32 pages, 130 zones)

Poids : exp1_reference_best.pt, entraîné uniquement sur le synthétique.
Jeu : 32 vraies pages de garde annotées (12 PDF natifs, 17 PDF scannés,
3 images), jamais utilisées pour l'entraînement. Mesure faite avec
**Ultralytics 8.4.227** (et non 8.4.239 comme pour l'entraînement) ;
imgsz 640, batch 16, précision normale. Résultat enregistré dans
docs/resultats_pages_reelles_exp1_reference_best.json.

| **Classe** | **Précision** | **Rappel** | **mAP@0,5** | **mAP@0,5:0,95** |
|------------|---------------|------------|-------------|------------------|
| Toutes     | 0,129         | 0,117      | 0,074       | 0,043            |
| theme      | 0,209         | 0,346      | 0,179       | 0,101            |
| auteurs    | 0,000         | 0,000      | 0,004       | 0,002            |
| encadrants | 0,086         | 0,029      | 0,010       | 0,005            |
| annee      | 0,223         | 0,094      | 0,103       | 0,065            |

**Le critère de 0,40 n'est pas atteint sur de vraies pages.** Il l'était
sur la validation et sur le test interne synthétiques. Ce résultat est
rapporté tel quel : aucun réglage n'a été fait d'après ce score.

## 8.6 Diagnostic : où le modèle se trompe

Pour chacune des 130 vraies zones, on a regardé ce que le modèle propose
(boîtes à partir d'un score de confiance de 0,05, seuil volontairement
bas). Quatre catégories : **trouvée** (boîte de la bonne classe
recouvrant au moins 50 % de la zone), **autre classe** (la zone est bien
recouverte, mais sous un autre nom), **mal placée** (boîte de la bonne
classe recouvrant de 10 à 50 %) et **aucune boîte** au même endroit.

| **Groupe (zones)** | **Trouvée** | **Autre classe** | **Mal placée** | **Aucune boîte** |
|--------------------|-------------|------------------|----------------|------------------|
| Toutes (130)       | 28          | 14               | 20             | 68               |
| theme (32)         | 24          | 0                | 0              | 8                |
| auteurs (32)       | 0           | 11               | 0              | 21               |
| encadrants (34)    | 1           | 1                | 19             | 13               |
| annee (32)         | 3           | 2                | 1              | 26               |
| PDF natifs (48)    | 11          | 4                | 5              | 28               |
| PDF scannés (70)   | 15          | 10               | 12             | 33               |
| Images (12)        | 2           | 0                | 3              | 7                |

Le modèle propose en moyenne **8,2 boîtes par page** (confiance au moins
0,25) alors qu'une page comporte 4 ou 5 zones : il se trompe souvent
avec assurance, ce qui fait chuter précision et mAP.

- **theme** est la classe la mieux trouvée (24 zones sur 32).
  **auteurs** n'est jamais trouvée avec la bonne classe ; **annee** est
  presque jamais détectée (26 zones sans boîte).

- Pour **encadrants**, 19 zones sur 34 ont une boîte de la bonne classe,
  mais mal placée. **Hypothèse non vérifiée** : la convention
  d'annotation des vraies pages (une boîte englobant plusieurs colonnes)
  diffère de celle des pages synthétiques (un seul bloc).

- Les PDF natifs et scannés donnent des résultats proches (environ 23 %
  et 21 % de zones trouvées) : la qualité du scan n'explique pas
  l'essentiel. Les images (12 zones) ne permettent aucune conclusion.

- **Interprétation prudente** : écart de domaine entre pages
  synthétiques (quatre mises en page, une police, un style de bruit) et
  vraies pages. Un entraînement avec de vraies pages devrait être essayé
  (expérience 2) ; rien n'indique à ce stade qu'il suffira.

# 9. Livrables et traçabilité

Tous les fichiers sont dans le dossier Google Drive
mnemia_detection_aelle ; aucun n'est publié sur GitHub.

| **Fichier ou dossier**      | **Contenu**                                                            | **Emplacement**      |
|-----------------------------|------------------------------------------------------------------------|----------------------|
| exp1_reference_best.pt      | Meilleur modèle (époque 90), 6,5 Mo                                    | poids/               |
| exp1_reference_last.pt      | Dernière sauvegarde (époque 100), 6,5 Mo                               | poids/               |
| results.csv, results.png    | Chiffres et courbes de chaque époque                                   | runs/exp1_reference/ |
| args.yaml                   | Paramètres exacts de l'entraînement                                    | runs/exp1_reference/ |
| environnement.json          | Versions, GPU, durée, empreintes                                       | runs/exp1_reference/ |
| exp1_validation_best/       | Métriques de validation, matrice de confusion, exemples de prédictions | runs/                |
| test_interne_final/         | Mesure du test interne (courbes, matrice, exemples)                    | runs/                |
| resultats_test_interne.json | Résultat du test interne (sert aussi de verrou)                        | docs/                |
| test_2epoques/              | Test technique de 2 époques, sans valeur de résultat                   | runs/                |
| dataset/                    | Jeu synthétique, manifeste et paramètres de génération                 | dataset/             |

**SHA-256 de best.pt :**
0d7211559ed9b0e0e05eaff1aaa8f2fa2a6a533cfcd1f2f96250fd4463c2d011

**SHA-256 de last.pt :**
98bb3ab7f755fec9a25c35116144fdfa445034f19f89a8e219d33f35d0eac7cc

# 10. Vraies pages : préparation, annotation et mesure

## 10.1 Autorisation

Un accord écrit du chef de département, couvrant l'usage des vraies
pages sur Colab, a été indiqué par l'auteure. Référence à compléter :
date et signataire. Les pages restent sur Google Drive, jamais sur
GitHub ni dans ce document.

## 10.2 Inventaire du dossier partagé (lecture seule)

- 378 PDF, dont **319 uniques** (59 copies exactes détectées par
  SHA-256) ; 1 PDF illisible, aucun protégé.

- Pages par PDF unique : 1 page : 31 ; 2 à 3 : 3 ; 4 à 10 : 4 ; 11 à 50
  : 143 ; plus de 50 : 137. L'essentiel du corpus est constitué de
  mémoires entiers : les pages de garde sont les premières pages.

- Première page : 159 en texte natif, 159 scannées ou sans texte. 48
  images, toutes en portrait.

## 10.3 Liste candidate, tirage et lots scellés

Une liste de **366 documents uniques** a été construite (159 PDF natifs,
159 PDF scannés, 48 images), chacun identifié par un doc_id (DOC- suivi
de 16 caractères de son SHA-256). Un tirage aléatoire (graine 42) a
produit 62 identifiants dont 50 principaux (20 PDF natifs, 20 PDF
scannés, 10 images) et 12 remplaçants. D'après le dépôt de l'équipe, le
test scellé v1 (82 documents) est synthétique ; l'auteure indique
qu'aucun lot de vrais mémoires n'est scellé.

## 10.4 Préparation des pages et annotation

- Les 50 pages ont été converties en images JPEG nommées par doc_id,
  plus grand côté ramené à 1754 pixels (les premiers rendus, trop
  variables, ont été refaits).

- 2 pages en paysage ont été mises de côté ; sur les 48 autres, **16
  n'étaient pas des pages de garde** (remplacées) : **32 pages
  annotées**.

- Annotation à la main, **sans l'aide du modèle**, avec un outil de
  dessin personnel, suivie d'un resserrage automatique des rectangles
  sur le texte et d'une relecture visuelle de toutes les pages dans le
  notebook.

- Règles : valeur seule sans étiquette ; **titres de colonnes exclus**
  des boîtes ; classe encadrants : **une boîte par zone** (rectangle
  englobant les blocs), sauf sur 1 page où l'année se trouve dans la
  zone et où les 3 boîtes encadrants restent séparées.

- Dossier de mesure : 32 images et 32 fichiers d'étiquettes, 0 erreur de
  format ; boîtes : theme 32, auteurs 32, annee 32, encadrants 34.

**Précautions.** Une seule personne a annoté ; la relecture a été faite
par la même personne. Des PDF différents peuvent être des versions d'un
même mémoire (non vérifié).

## 10.5 Mesure

Voir 8.5 et 8.6 : mAP@0,5 = 0,074 sur ces 32 pages, très en dessous du
critère de 0,40.

## 10.6 Expérience 2 : entraînement avec de vraies pages (décidée, à compléter)

Décision du 20 décembre : tenter un entraînement mêlant des pages
réelles annotées et des pages synthétiques. Protocole : annoter 40 à 60
**autres** vraies pages, issues de documents différents de ceux du lot
de mesure (comparaison de ressemblance entre pages pour écarter les
quasi-doublons) ; entraîner (mêmes réglages que l'expérience 1, un seul
changement : les données) ; remesurer sur les **mêmes 32 pages**,
restées intactes. Résultat : **à compléter**.

Solution de repli prévue par le cahier des charges si le détecteur reste
peu précis : zones fixes ou régression légère. Non évaluée à ce jour.

# 11. Difficultés rencontrées

| **Difficulté**               | **Ce qui s'est passé**                                                                                                                                                | **Décision**                                                                                               |
|------------------------------|-----------------------------------------------------------------------------------------------------------------------------------------------------------------------|------------------------------------------------------------------------------------------------------------|
| Version d'Ultralytics        | Installation demandée en 8.4.227, mais Python chargeait la 8.4.239 après redémarrage. Cause non élucidée.                                                             | Documenter la version réellement utilisée (8.4.239), écrite dans les journaux.                             |
| Coupure de session           | Interruption après l'époque 40.                                                                                                                                       | Reprise avec resume ; durée totale recalculée (472 s).                                                     |
| Écart 0,952 / 0,963          | Hypothèse de la taille des lots réfutée ; demi-précision en cause (0,9531).                                                                                           | Mesure retenue en précision normale.                                                                       |
| Lot scellé de vrais mémoires | L'équipe dispose d'un outil qui réserve 40 % des vrais mémoires à une évaluation scellée ; les listes sont privées. Le test scellé v1 (82 documents) est synthétique. | Vérification auprès de la responsable du découpage, avant toute ouverture : réponse « rien n'est scellé ». |
| Pages réelles                | Corpus formé surtout de mémoires entiers ; 16 premières pages sur 48 n'étaient pas des pages de garde.                                                                | Utiliser la première page de chaque PDF, après contrôle visuel ; remplacer les pages non conformes.        |
| Version à la mesure réelle   | La mesure sur vraies pages a tourné avec Ultralytics 8.4.227 au lieu de 8.4.239.                                                                                      | Documenter la version réelle ; mêmes poids ; confirmation possible plus tard.                              |
| Écart de domaine             | mAP@0,5 de 1,000 (validation synthétique) à 0,074 (vraies pages).                                                                                                     | Diagnostic par zone (8.6) puis expérience 2 avec de vraies pages.                                          |

# 12. Limites

- Le modèle n'a été entraîné et mesuré que sur des **pages
  synthétiques** d'un même générateur (quatre mises en page
  d'entraînement, une police et un style de défauts limités).

- La validation reprend les mises en page de l'entraînement, et le test
  interne est petit (50 pages) ; il est maintenant « consommé » : aucun
  réglage ne doit en dépendre.

- **Performance sur de vrais mémoires : faible** (mAP@0,5 = 0,074 sur 32
  pages) pour le modèle entraîné sur le synthétique ; aucun résultat de
  ce document ne doit être présenté comme une performance garantie.

- La mesure réelle ne porte que sur **32 pages et 130 zones**, annotées
  et relues par une seule personne ; les résultats par type de source
  (12 natifs, 17 scannés, 3 images) restent indicatifs.

- Une seule graine (42) a été utilisée : la variabilité d'un
  entraînement à l'autre n'est pas estimée.

- Le choix du seuil de confiance n'a pas été étudié ; la vitesse de
  détection sur processeur seul (sans GPU) n'a pas été mesurée.

- Les pages générées sont presque droites (rotation jusqu'à 2,5°) : les
  photos fortement inclinées ne sont pas couvertes.

# 13. Pistes d'amélioration

- Entraîner avec de vraies pages annotées (expérience 2, section 10.6)
  et remesurer sur les 32 mêmes pages.

- Vérifier la convention d'annotation des encadrants (une boîte par
  zone) par rapport aux pages synthétiques, et mesurer l'effet d'une
  autre convention sur un jeu séparé.

- Diversifier le générateur : plus de mises en page, de polices, de
  scans et de photos.

- Essayer une taille d'image de 800 si la zone annee, plus petite, était
  moins bien trouvée sur de vraies pages ; ne changer qu'un paramètre à
  la fois.

- Répéter l'entraînement avec plusieurs graines pour estimer la
  variabilité.

- Choisir un seuil de confiance sur la validation et mesurer le temps de
  détection sur processeur.

- Prévoir, à l'intégration, la conversion des boîtes YOLO normalisées
  vers le contrat en pixels de l'équipe.

# 14. Refaire l'expérience

1.  Ouvrir Google Colab avec un GPU (type d'exécution : GPU T4) et
    monter Google Drive.

2.  Placer generateur_pages.py dans mnemia_detection_aelle ; générer le
    jeu (200 / 50 / 50 pages, graines indiquées en 4.2) et vérifier
    qu'il n'y a aucune erreur de format.

3.  Installer Ultralytics et noter la version réellement chargée
    (8.4.239 lors de ces expériences).

4.  Lancer l'entraînement avec les paramètres de la section 6 (graine
    42).

5.  Mesurer best.pt sur la validation (split val, imgsz 640, batch 16,
    précision normale).

6.  Ouvrir le test interne **une seule fois**, après avoir noté
    l'empreinte SHA-256 des poids.

7.  Vérifier les empreintes SHA-256 des poids avant toute publication.
