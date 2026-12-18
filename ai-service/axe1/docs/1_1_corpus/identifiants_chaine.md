# Identifiants et lecteur commun du corpus (MNM-XXXXXX)

Mise à jour du 18/12/2026. Tous les travaux de l'axe 1 qui lisent le corpus synthétique passent désormais par
`commun/corpus.py` et n'emploient qu'un format d'identifiant, celui du contrat : `MNM-` suivi de six chiffres.
Le contrat (`commun/contrats.py`, motif `^MNM-[0-9]{6}$`) n'a pas changé.

## Plages réservées

| Plage | Contenu | Produit par |
|---|---|---|
| `MNM-000001` à `MNM-199999` | corpus principal (développement et test scellé) | `sous_axe_1_1_corpus/construire_corpus.py` |
| `MNM-200001` à `MNM-299999` | lots synthétiques nommés : lot `LL`, rang `n` -> 200000 + 1000 x LL + n | voir le tableau des lots |
| `MNM-300001` à `MNM-349999` | PDF de démonstration des scans | `generateurs/scans_synthetiques/generer_pdf_demo.py` |
| `MNM-350001` à `MNM-399999` | pages jouets de la détection | `sous_axe_1_3_detection/yolo/make_toy_dataset.py` |
| `MNM-400001` à `MNM-499999` | documents réels, numérotés par un registre privé (SHA-256 -> identifiant) | `manifeste/inventaire.py`, `donnees_reelles/inventaire.py`, `integration_recette/pipeline.py --registre` |
| `MNM-500001` à `MNM-899999` | scans simulés d'un document synthétique : identifiant source + 500 000 | `generateurs/scans_synthetiques/simuler_scans.py` |

| Lot | Plage | Contenu |
|---|---|---|
| 0 | `MNM-200001`… | 6 couvertures d'exemple (`sous_axe_1_1_corpus/exemples/couvertures`, ex-`SYN-MEM-0001` à `0006`) |
| 1 | `MNM-201001`… | lot60 (version 1, historique) |
| 2 | `MNM-202001`… | lot60b : couvertures `MNM-2020NN`, scans `MNM-7020NN` (ex-`SYN-MEM-00NN` et `SYN-MEM-00NN_SCAN`) |
| 3 | `MNM-203001`… | lot témoin de la détection (ex-`DOC-…`, `page_00N`) |
| 10 | `MNM-210001`… | couvertures générées par `couvertures_synthetiques.py` (défaut, `--lot` pour un autre lot) |
| 11 | `MNM-211001`… | documents « autre » provisoires (`autres_provisoires.py`, ex-`PROV-AUT-`) |

Les formes `DOC-` (empreinte SHA-256), `R` + 12 hexadécimaux, `SYN-MEM-`, `SYN_M_`, `TOY_M_`, `PROV-AUT-`, le format du
cahier des charges `S99_M_2026_001` et le suffixe `_SCAN` ne sont plus produits. La table
`resultats/1_1_corpus/correspondance_anciens_identifiants.csv` relie chaque ancien identifiant publié au nouveau ;
`sous_axe_1_1_corpus/annotation/renommer_vers_doc_id.py --lot <lot>` convertit des fichiers restés aux anciens noms.

## Lecteur commun

| Fonction | Entrée | Sortie |
|---|---|---|
| `charger_corpus(config)` | `documents.json`, `annotations.json`, `decoupage.json` sous `MNEMIA_AXE1_DONNEES` | liste de `DocumentCorpus` (doc_id, label, type_pdf, pli, split, PDF, page 1, boîtes, champs), triée |
| `du_split(documents, nom)` | `entrainement` ou `validation` | documents du split (pli 0 = validation) |
| `verifier_doc_id`, `doc_id_depuis_nom`, `plage_de` | identifiant ou nom de fichier (`MNM-000012_p1.png`) | identifiant contrôlé, ou `None` ; nom de la plage |
| `id_lot(lot, rang)` | nom ou numéro de lot, rang | identifiant du lot nommé |
| `RegistreIdentifiants(chemin)` | registre privé JSON des documents réels | `identifiant(sha256)`, `enregistrer()` |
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
| Scans simulés (DJONTU) | `SYN_M_0001_SCAN`, page JPEG | `MNM-5xxxxx` à `MNM-8xxxxx`, pages PNG, `documents.json` et `annotations.json` au contrat, même groupe que la source | `resultats/1_1_corpus/scans_simules_corpus_controle.json` (20/20 conformes, mAP 1,0 de l'heuristique sur les boîtes recalculées) |
| Jeu YOLO, prédiction et mAP (DJONTU, NGETCHOU) | contrat du cahier des charges seulement, splits `train.json` | lecture du contrat de la chaîne et de `decoupage.json` ; `predictions.json` au contrat | `resultats/1_3_detection/yolo_depuis_corpus.json` (226 fichiers identiques à `donnees_detection`) |
| Normalisation GRU (DONTSAGUE) | contrôle sur un fichier à fournir | `--corpus` : 392 textes d'entraînement | `resultats/1_2_classification/controle_normalisation_gru.json` (0 mot perdu) |

## Seconde passe du 18/12 : le reste de l'axe

| Travail | Avant | Après |
|---|---|---|
| Inventaire et vérification du manifeste (HALIMATOU) | `DOC-` + 16 hex | synthétique : nom du fichier ; réel : registre privé (`--registre`) ; vérification contre le registre |
| `documents.json` des splits (BEBEY) | `DOC-` | `MNM-` exigé (ligne hors contrat refusée) |
| Inventaire des vrais mémoires (`donnees_reelles/`) | `R` + 12 hex | registre privé `<prive>/registre_identifiants.json` |
| Découpage réel et archive scellée (DASSI) | membres `DOC-…` | membres `MNM-4xxxxx` |
| Contrôle automatique (NGETCHOU) | `S99_M_2026_001` par défaut | `MNM-XXXXXX` par défaut ; plage réelle et origine cohérentes |
| Rendu des pages et des couvertures (MENEHENOUE) | `DOC-` + SHA-256 | identifiant lu dans le nom ; `doc_id_hors_contrat` sinon |
| Couvertures et « autres » synthétiques (NOUMEDEM) | `SYN-MEM-`, `PROV-AUT-` | lots 10 et 11 ; exemples du dépôt renommés (lot 0) |
| Kit d'annotation (KONO) | `SYN-MEM`, `DOC-`, `--strip-suffix` | identifiant lu dans le nom ; `renommer_vers_doc_id.py --lot` pour les anciens fichiers ; `lots.py` exclut un identifiant hors contrat |
| Lot témoin 1.3 (TCHATCHOUANG) | `DOC-…` | `MNM-203001` à `MNM-203005` |
| Chaîne de bout en bout (`pipeline.py`) | nom du fichier pris tel quel | identifiant lu dans le nom, ou registre (`--registre`) ; sinon rejet dans `erreurs.json` |
| Résultats publiés du lot60b et des exemples | `DOC-`, `SYN-MEM-` | convertis (`pages_index.csv`, `manifest_scans60_synthetiques.csv`, `index_images_224_lot60b_*.csv`, `manifest_exemples.csv`) |

Hors du code de l'axe 1, donc non modifié : la branche `axe1/tchakoeng-franky-classes-protocole-boites-yolo`, qui
touche l'ancienne arborescence `ai-service/detection/` et y remplace `DOC-` par `SYN-MEM-NNNN` (sens contraire).
