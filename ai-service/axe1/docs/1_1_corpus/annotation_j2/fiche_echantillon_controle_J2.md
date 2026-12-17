# Échantillon contrôlé du premier lot (Jour 2)

**Livrable :** registre d'assignation des lots + échantillon contrôlé et anomalies remontées.

## Procédure
1. `python scripts/repartir_lots.py --covers pages/ --annotateurs "A1,A2,A3,A4" --controleur CONTROLEUR --taille-lot 15 --lot-double LOT01 --double 0.10 --seed 42 --date 2026-12-17 --out registre_lots.csv`
2. Envoyer à chaque annotateur son lot (dossier privé, jamais GitHub).
3. Les images marquées `double_annotation = oui` sont annotées par l'annotateur **et** par le contrôleur, séparément.
4. À réception : `scripts/check_yolo_export.py --classes config/data.yaml` sur chaque export, puis `rapport_accord.py` sur le premier lot doublement annoté.

## Compte rendu
- Lot contrôlé : LOT__ ; pages doublement annotées : __
- Accord global : __ % ; classe la plus en désaccord : __
- Anomalies remontées à 1.3 (règle ambiguë, outil, export) :
  1. ...
- Actions : clarifier la règle ___ dans `02_fiche_regles_annotation.md` (version ___).
