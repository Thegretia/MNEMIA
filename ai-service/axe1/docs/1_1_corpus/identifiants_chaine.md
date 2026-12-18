# Identifiants et lecteur commun du corpus (MNM-XXXXXX)

Mise à jour du 18/12/2026. Tous les travaux de l'axe 1 qui lisent le corpus synthétique passent désormais par
`commun/corpus.py` et n'emploient qu'un format d'identifiant, celui du contrat : `MNM-` suivi de six chiffres.
Le contrat (`commun/contrats.py`, motif `^MNM-[0-9]{6}$`) n'a pas changé.

## Plages réservées

| Plage | Contenu | Produit par |
|---|---|---|
| `MNM-000001` à `MNM-399999` | corpus principal (développement et test scellé) | `sous_axe_1_1_corpus/construire_corpus.py` |
| `MNM-400001` à `MNM-449999` | PDF de démonstration des scans | `generateurs/scans_synthetiques/generer_pdf_demo.py` |
| `MNM-450001` à `MNM-499999` | pages jouets de la détection | `sous_axe_1_3_detection/yolo/make_toy_dataset.py` |
| `MNM-500001` à `MNM-999999` | scans simulés : numéro source + 500 000 (`MNM-000123` -> `MNM-500123`) | `generateurs/scans_synthetiques/simuler_scans.py` |

Les formes `DOC-` (empreinte SHA-256), `SYN-MEM-`, `SYN_M_`, `TOY_M_` et le suffixe `_SCAN` ne sont plus
produites par ces modules. Le manifeste du corpus réel (`donnees_reelles/`, `DOC-`) n'est pas touché par
cette mise à jour.

## Lecteur commun

| Fonction | Entrée | Sortie |
|---|---|---|
| `charger_corpus(config)` | `documents.json`, `annotations.json`, `decoupage.json` sous `MNEMIA_AXE1_DONNEES` | liste de `DocumentCorpus` (doc_id, label, type_pdf, pli, split, PDF, page 1, boîtes, champs), triée |
| `du_split(documents, nom)` | `entrainement` ou `validation` | documents du split (pli 0 = validation) |
| `verifier_doc_id`, `doc_id_depuis_nom` | identifiant ou nom de fichier (`MNM-000012_p1.png`) | identifiant contrôlé, ou `None` |
| `id_scan_simule`, `id_source_du_scan` | identifiant | identifiant du scan, ou de sa source |
| `boite_xywh`, `boite_contrat` | boîte du contrat (x0, y0, x1, y1 ; `THEME`…) ou `[x, y, w, h]` (`titre`…) | l'autre format |

Garanties : le test scellé n'est jamais lu (un document hors `developpement` lève une erreur) ; les boîtes sont
dans le repère de la page 1 rendue au `dpi_rendu` (150 dpi).

## Travaux alignés le 18/12

| Travail | Avant | Après | Preuve |
|---|---|---|---|
| Index du classifieur (HALIMATOU) | 6 exemples `SYN-MEM`, texte de vérité | 490 documents du développement, pli, split, texte vu par la chaîne | `resultats/1_2_classification/index_classifieur.csv` (490 lignes, texte de la chaîne pour 490) |
| Pipeline image (MENEHENOUE) | identifiant `DOC-` + SHA-256 | identifiant lu dans le nom ; `--corpus` ; forme portrait 320 x 224 | `resultats/1_2_classification/index_images_320x224.csv` (490 pages, 0 alerte, 7 s) |
| Branche MobileNetV3 (NOUMEDEM) | index CSV propres | `rows_from_corpus`, `cv` au protocole de la chaîne | `tests/test_corpus_mnm.py` ; comparaison au pli 0 ci-dessous |
| Scans simulés (DJONTU) | `SYN_M_0001_SCAN`, page JPEG | `MNM-5xxxxx` ou `MNM-9xxxxx`, pages PNG, `documents.json` et `annotations.json` au contrat, même groupe que la source | `resultats/1_1_corpus/scans_simules_corpus_controle.json` (20/20 conformes, mAP 1,0 de l'heuristique sur les boîtes recalculées) |
| Jeu YOLO, prédiction et mAP (DJONTU, NGETCHOU) | contrat du cahier des charges seulement, splits `train.json` | lecture du contrat de la chaîne et de `decoupage.json` ; `predictions.json` au contrat | `resultats/1_3_detection/yolo_depuis_corpus.json` (226 fichiers identiques à `donnees_detection`) |
| Normalisation GRU (DONTSAGUE) | contrôle sur un fichier à fournir | `--corpus` : 392 textes d'entraînement | `resultats/1_2_classification/controle_normalisation_gru.json` (0 mot perdu) |
