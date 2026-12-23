# Protocole : lot de scans synthétiques traçables (sous-axe 1.1, jour 1)

## Mise à jour du 18/12 : identifiants de la chaîne et lot tiré du corpus

* Le scan de `MNM-000123` s'appelle `MNM-500123` (numéro source + 500 000). Le suffixe `_SCAN` et les
  identifiants `SYN_M_` ne sont plus produits ; un fichier source dont le nom n'est pas un identifiant
  `MNM-XXXXXX` est refusé. `generer_pdf_demo.py` numérote ses PDF à partir de `MNM-300001`.
* Toutes les pages sont écrites en PNG au nommage de la chaîne (`pages/MNM-500123_p1.png`) ; le manifeste
  donne pour chaque page `image`, `largeur`, `hauteur` et `sha256`.
* `--corpus` tire les PDF numériques du développement (jamais le test), au `dpi_rendu` de la chaîne, et écrit
  en plus `manifest/documents.json` et `manifest/annotations.json` validés par le contrat. Chaque scan garde
  le `groupe` de sa source : un document et son scan restent du même côté d'un découpage.

| | Valeur |
|---|---|
| Entrée | `--corpus` (MNEMIA_AXE1_DONNEES) ou `--sources` (dossier `MNM-XXXXXX.pdf`) |
| Sortie | `pdf/`, `pages/`, `scans_manifest.json`, et avec `--corpus` `manifest/documents.json`, `manifest/annotations.json` |
| Commande | `python sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py --corpus --n 20 --out <dossier>` |
| Contrôle | `verifier_scans.py --sources <données>/corpus/pdf --scans <dossier>` |

Résultat du 18/12 (`resultats/1_1_corpus/scans_simules_corpus_controle.json`) : 20 scans, 20/20 conformes,
contrats valides ; sur les 8 mémoires, l'heuristique de détection de la chaîne retrouve les quatre zones
recalculées avec une mAP@0,5 de 1,0.

Les lots historiques `lot60` et `lot60b` ci-dessous gardent leurs anciens identifiants ; ils ne sont pas régénérés.


Responsable : DJONTU MOAFO Géraud-René · Date : 16 déc. 2026 · Niveau de données : **N0 (100 % synthétique)**

## But
Fournir des PDF qui ressemblent à des scans (PDF « image », sans couche texte) pour tester classification,
détection (1.3) et OCR (1.4), tout en gardant pour chaque scan un lien vérifiable vers le `doc_id` du PDF numérique d'origine.

## Chaîne
1. `sous_axe_1_1_corpus/generateurs/scans_synthetiques/generer_pdf_demo.py` : PDF numériques synthétiques `SYN_M_0001.pdf`… (noms fictifs, mention
   « DOCUMENT SYNTHÉTIQUE » en pied de page) + `annotations_sources.json` (4 zones, boîtes `[x,y,w,h]` à 200 dpi).
   À remplacer par les PDF du générateur officiel 1.1 dès qu'ils existent : le script de scan accepte tout dossier `<doc_id>.pdf`.
2. `sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py` : pour chaque page, rendu 200 dpi, teinte papier, rotation ±1,5° et décalage ±15 px
   puis flou gaussien (0,3 à 1,0), bruit (σ 3 à 8), ombre de reliure éventuelle, JPEG (qualité 60 à 85), PDF image.
   Paramètres tirés par `random.Random(f"{seed}:{doc_id}")` : **lot reproductible** à l'identique.
3. `sous_axe_1_1_corpus/generateurs/scans_synthetiques/verifier_scans.py` : contrôle du rattachement, rapport `rapport_verification.json`, code retour 0/1.

## Traçabilité
- `scan_id = doc_id + "_SCAN"` ; le `doc_id` source est aussi écrit dans les métadonnées du PDF (`keywords: doc_id=…`).
- `scans_manifest.json` : par scan, `doc_id`, `scan_id`, `source_sha256`, `scan_sha256`, `page_garde_sha256`, nombre de pages, dpi et
  paramètres de dégradation exacts.
- `annotations_scans.json` : les boîtes des 4 zones recalculées après rotation et décalage, prêtes pour `contract_to_yolo.py`.

## Contrôles du vérificateur
Source présente et empreinte inchangée · scan présent et empreinte inchangée · page de garde présente · `scan_id` cohérent ·
`doc_id` dans les métadonnées · même nombre de pages · aucune couche texte · marquage N0 · pas de doublon ni d'orphelin.

## Garde-fou données réelles
`simuler_scans.py` refuse toute source dont le texte ne contient pas « SYNTHÉTIQUE ». Les vrais mémoires scannés (niveau N2) ne passent
donc jamais dans la chaîne, et ne doivent aller ni sur GitHub ni sur Colab/Kaggle. Ils peuvent servir, en local seulement, à calibrer
les plages de dégradation (statistiques agrégées, sans image ni texte recopiés).

## Reproduire
```bash
pip install pymupdf pillow numpy pytest
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/generer_pdf_demo.py --out data/synthetique/pdf --n 20
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py --sources data/synthetique/pdf --out data/synthetique/scans \
       --annotations data/synthetique/annotations_sources.json
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/verifier_scans.py --sources data/synthetique/pdf --scans data/synthetique/scans
pytest tests/test_scans_synthetiques.py -q
```
Résultat du 16 déc. : 20/20 scans rattachés, conforme = True ; 7/7 tests passés.

## Lot officiel « lot60 » (16 déc. au soir)
Source : dossier Drive `lot_60_couvertures_synthetiques/lot60` de l'équipe 1.1 (60 pages de garde PNG 1240×1754, soit A4 à **150 dpi**,
labels YOLO 4 classes, `fields/*.json` avec `box_px` [x0,y0,x1,y1], `index.csv` avec `source_kind=synthetic`).
```bash
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py --sources lot60/images --index lot60/index.csv \
       --labels-yolo lot60/labels --fields lot60/fields --dpi 150 --out lot60_scans
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/verifier_scans.py --sources lot60/images --scans lot60_scans
```
Résultat : **60/60 scans SYN-MEM-xxxx_SCAN rattachés, conforme = True**, 0 source refusée ; 8/8 tests passés.
Sorties : `pdf/` (PDF image), `pages/` (JPG 1240×1754), `labels/` (YOLO recalculé), `fields/` (box_px recalculées,
`doc_id_source`), `annotations_scans.json` (contrat [x,y,w,h]), `scans_manifest.json`, `rapport_verification.json`.

Anomalies relevées sur le lot60 (à transmettre à 1.1) :
- images à 150 dpi alors que le contrat fixe 200 dpi pour les boîtes `[x,y,w,h]` ;
- la boîte `ANNEE` englobe le libellé « Année académique » alors que le guide d'annotation demande les chiffres seuls.

## Lot v2 « lot60b » (version retenue, 16 déc. 22 h 50)
Source : Drive `lot_60_couvertures_v2/lot60b` (60 pages, styles enspd 26 / classique 34, 1240×1754 à 150 dpi).
```bash
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/controler_lot.py --lot lot60b --lot-precedent lot60 --out lot60b_scans/rapport_qualite_lot60b.md
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py --sources lot60b/images --index lot60b/index.csv --labels-yolo lot60b/labels \
       --fields lot60b/fields --dpi 150 --lot lot60b --out lot60b_scans
python sous_axe_1_1_corpus/generateurs/scans_synthetiques/verifier_scans.py --sources lot60b/images --scans lot60b_scans
```
Résultat : **60/60 scans rattachés, conforme = True** ; niveaux de dégradation léger 27 / moyen 23 / fort 10 ; 9/9 tests passés.

Dégradations v2 (tirées par doc_id, reproductibles) : niveau léger/moyen/fort qui module toutes les plages ; encre délavée ;
teinte papier ; rotation et décalage ; flou ; éclairage non uniforme ; pliure ; ombre de reliure ; perforations ; bruit et
poussière ; JPEG 35 à 85. Seules rotation et décalage déplacent le contenu : labels YOLO, `fields` et `annotations_scans.json`
sont recalculés exactement.

Contrôle qualité du lot v2 (`controler_lot.py`) : 0 erreur bloquante, mais
- 36 boîtes `annee` incluent « Année académique » et 26 boîtes `titre` incluent « THÈME : » (contraire au guide) ;
- 12 années écrites « 2024/2025 » (normaliser vers 2025 dans `valeurs`) ;
- **26 doc_id identiques à lot60 avec un contenu différent** : un doc_id doit désigner un seul contenu ; versionner les identifiants
  ou ne garder qu'une version dans le corpus. Le manifeste des scans garde `source_sha256` et `lot_source` pour lever l'ambiguïté.

## Limites (P0)
Une seule page de garde annotée par document ; pas encore de pliure, tache, tampon ni photo prise au téléphone ;
plages de dégradation fixées à la main, à calibrer sur les vrais scans en local.

## Dans ce dépôt
- Code : `sous_axe_1_1_corpus/generateurs/scans_synthetiques/` (dépendances : `requirements.txt` du même dossier).
- Tests : `pytest -q tests/test_scans_synthetiques.py` (7 tests, environ 30 s).
- Les lots générés vont dans `data/` (ignoré par git) : seuls le code et ce protocole sont versionnés.
