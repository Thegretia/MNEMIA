# Pipeline complet et version v1.1.0 pour les vrais mémoires

> Mise à jour du 22 décembre 2026 : v1.2.0 corrige v1.1.0 d'après de vrais documents et la dépasse nettement (0,793 contre 0,621 de champs exacts sur la moitié de contrôle). Utiliser `--version v1.2.0` pour les vrais mémoires. Voir [evaluation_vrais_memoires.md](evaluation_vrais_memoires.md).

> Mise à jour du 23 décembre 2026 (D25) : avec v1.2.0, `python -m integration_recette.pipeline --entree memoire.pdf --sortie <sorties> --version v1.2.0` suffit pour un fichier au nom quelconque. `--registre` n'est plus nécessaire : le registre `registre_identifiants.json` de `MNEMIA_AXE1_DONNEES` est utilisé.

Une commande transforme un dossier de PDF ou de photos de couverture en fiches de catalogue.

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=/chemin/prive/mnemia_axe1
python -m integration_recette.pipeline --entree <dossier> --sortie <sorties> --version v1.1.0 --registre <prive>/registre_identifiants.json
```

`--registre` numérote les vrais documents (`MNM-400001` et suivants) ; il est inutile si les fichiers se nomment déjà `MNM-XXXXXX.pdf`. Sans `--version`, la chaîne utilise v1.0.0, la version de la recette.

## Étapes

| Étape | Entrée | Ce qui est fait | Code |
|---|---|---|---|
| 1. Entrée | PDF, JPG, PNG | une image devient un PDF d'une page A4, orientation EXIF appliquée ; un fichier illisible va dans `erreurs.json` sans arrêter le lot | `commun/images.py`, `integration_recette/pipeline.py` |
| 2. Ingestion | PDF | texte natif ou scan, rendu à 150 dpi des deux premières pages, page tournée remise à l'endroit (D17) | `commun/orientation.py`, `sous_axe_1_1_corpus/scan.py` |
| 3. Classification | pages 1 et 2 | mémoire ou autre : GRU sur le texte, MobileNetV3-Large sur l'image, fusion, repli si une modalité manque | `sous_axe_1_2_classification/` |
| 4. Détection | page 1 | quatre zones : règles sur les libellés, arbitrées par YOLOv8n | `sous_axe_1_3_detection/regles_couverture_reelle.py` |
| 5. Contrôle des crops | zones | crop vide : pas d'OCR, champ vide et confiance 0 ; texte clair sur fond sombre inversé | `sous_axe_1_4_extraction/qualite_crops.py` |
| 6. Extraction | zones | texte natif lu colonne par colonne, ou Tesseract ; titres, fonctions et matricules retirés | `extraire.py`, `normalisation_reelle.py` |
| 7. Catalogue | champs | `predictions.json`, `extraction.json`, `catalogue.csv`, relu et contrôlé avant la fin ; `filename` rappelle le fichier déposé (D24), à ne pas publier car un nom de fichier contient souvent celui de l'auteur | `export_catalogue.py` |
| 8. Vérification humaine | champs vides ou peu sûrs | file de vérification ; aucun poids n'est modifié | `boucle_controlee/` |

## Ce que v1.1.0 change par rapport à v1.0.0

La classification est identique, avec les mêmes poids. Seules les étapes 4 à 6 changent.

| Cas des vraies couvertures | v1.0.0 | v1.1.0 |
|---|---|---|
| « THEME : … » en caractères ordinaires, logo plus grand | prend la suite de lignes la plus haute, donc parfois l'en-tête | suit le libellé, puis le retire du thème |
| encadrants académiques et professionnels sur deux colonnes | lit une seule colonne | réunit les colonnes et les lit l'une après l'autre |
| « Maître de conférences », « Responsable logiciel », matricule | gardés comme des noms | écartés |
| « Année académique : 2024 - 2025 », coupé après 2024 par l'OCR | 2024 | zone étendue à droite : 2025 |
| « Effectué du 3 février au 4 juillet 2025 » | peut devenir l'année | ignoré |
| champ non trouvé | silencieux | envoyé en vérification humaine |

### Rôle de YOLOv8n

Poids : `best.pt` de TCHAKOENG, appris sur de vraies pages, donc **privés**. À placer dans `$MNEMIA_AXE1_DONNEES/modeles/detection/yolov8n_v1/best.pt`. Le SHA-256 est contrôlé contre `modeles_publies/v1.1.0/version.json`. Poids absents : la chaîne continue avec les règles seules et le journal le dit. Empreinte différente : arrêt.

Arbitrage, classe par classe :

1. une zone prouvée par le texte (libellé, ou année lisible) l'emporte ;
2. une zone trouvée par sa position est gardée, sauf si YOLO désigne un autre endroit avec une confiance d'au moins 0,5 ;
3. une zone que les règles ne trouvent pas vient de YOLO (confiance d'au moins 0,25).

## Mesures

**Non-régression sur le synthétique** : 226 mémoires du développement, 904 champs de couverture, comparaison appariée (`resultats/1_4_extraction/couvertures_reelles_non_regression.json`).

| Version | mAP@0,5 | Champs exacts (IC à 95 %) | Contre v1.0.0 (McNemar) |
|---|---|---|---|
| v1.0.0 | 0,986 | 0,968 (0,955 à 0,981) | |
| v1.1.0 sans YOLO | 0,991 | 0,970 (0,958 à 0,981) | 4 gagnés, 2 perdus, p = 0,69 |
| v1.1.0 | 0,991 | 0,976 (0,965 à 0,986) | 9 gagnés, 2 perdus, p = 0,065 |

Aucune régression ; le gain n'est pas significatif au seuil de 5 %. Les règles d'arbitrage ont été ajustées une fois sur ces mêmes documents (point 2, seuil de 0,5, et priorité à l'année lue) : ce tableau prouve l'absence de dégradation, pas un gain.

**Démonstration** : 10 PDF neufs, 10 labels corrects sur 10 dans les deux versions ; champs exacts 17 sur 20 avec v1.0.0 et 19 sur 20 avec v1.1.0.

**Une vraie couverture** (image, deux colonnes d'encadrants) : v1.0.0 donne 1 champ juste sur 4, v1.1.0 en donne 4 sur 4. Cette page a servi à écrire les règles : c'est un exemple, pas une mesure.

**Temps** (O5, 98 documents de validation, 2 cœurs, sans GPU) : 0,31 s de CPU par page (0,24 à 0,39), maximum 1,28 s, pour une cible de 30 s.

## Ce qui n'est pas prouvé

Écrit le 21 décembre, avant la mesure de D23. La performance de v1.1.0 sur les vrais mémoires n'était pas mesurée. Le notebook `notebooks/colab_donnees_reelles.ipynb` lance v1.0.0 et v1.1.0 sur les mêmes documents et compare les détecteurs sur des pages annotées. Tant que cette mesure manque, v1.1.0 reste **candidate** : elle n'est ni promue ni utilisée par défaut. La règle 6 de [regles_decision.md](regles_decision.md) demande en plus un gain significatif avant de retenir par défaut un détecteur sous AGPL-3.0.
