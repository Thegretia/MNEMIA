# Scripts du Jour 2 : rôle de chacun
Tous prennent les classes depuis `config/data.yaml` (`--classes config/data.yaml`) : une seule source de vérité.

| Script | Rôle | Quand l'utiliser |
|---|---|---|
| `scripts/lots.py` | Répartit les documents du **vrai manifeste** entre 1.1 et 1.3, réserve le test scellé à 1.1 | Dès que 1.1 fournit un manifeste complet (colonne `split` renseignée, sinon le script s'arrête) |
| `scripts/repartir_lots.py` | Répartit des **images de couvertures** en lots numérotés + registre (lot_id, image, annotateur, contrôleur) | Lot synthétique lot60b ; tout lot sans manifeste |
| `scripts/renommer_vers_doc_id.py` | Renomme des labels (ou images) `SYN-MEM-NNNN…` ou `DOC-…` en `<doc_id>_p1` de la chaîne (`--lot lot60b`, `--index` pour les `DOC-`) | Labels de référence du lot60b, ou export d'un annotateur resté aux anciens noms |
| `scripts/fusionner_splits.py` | Ajoute la colonne `split` au `manifest.csv` à partir de `train.txt`, `validation.txt`, `test.txt` | Quand DASSI aura généré de vraies listes |
| `scripts/aligner_labels.py` | Renomme les labels pour qu'ils portent le même nom que l'image | Si les noms image / label diffèrent (cas du lot60b : `_p001`) |
| `scripts/check_yolo_export.py` | Contrôle de format d'un export YOLO (IDs, plage 0-1, doublons de classe, fichiers manquants) | Sur chaque export avant tout autre contrôle |
| `scripts/controle.py` | Contrôle rapide de deux dossiers, IoU ≥ 0,80, ignore les fichiers invalides | Vérification rapide annotateur / référence |
| `scripts/rapport_accord.py` | Accord par classe, taux de corrections, CSV détaillé, rapport Markdown | Rapports de contrôle (J2 à J5) |

Identifiant officiel (depuis le 18/12) : celui de la chaîne, `MNM-XXXXXX` ; lot60b : couvertures `MNM-202001`…, scans `MNM-702001`… ; images `<doc_id>_p1`.

Commandes types (lot60b) :
```
python scripts/renommer_vers_doc_id.py --lot lot60b --src pages/ --out pages_mnm/
python scripts/repartir_lots.py --covers pages_mnm/ --annotateurs "A1,A2,A3,A4" --controleur CONTROLEUR --taille-lot 15 --lot-double LOT01 --double 0.10 --seed 42 --date 2026-12-17 --out registre_lots_J2.csv
python scripts/aligner_labels.py --images pages_mnm/ --labels labels_mnm/ --out ref_labels/ --strip-suffix _p1
python scripts/check_yolo_export.py --images pages/ --labels EXPORT --classes config/data.yaml
python scripts/rapport_accord.py --ref EXPORT_ANNOTATEUR --other EXPORT_CONTROLEUR --classes config/data.yaml --attendu 15 --registre registre_lots_J2.csv --out accord_LOT01.md --csv details_LOT01.csv
```
Le registre réel contient des noms de personnes : il est attaché au ticket JIRA, il n'est **pas** versionné (voir `.gitignore`).
