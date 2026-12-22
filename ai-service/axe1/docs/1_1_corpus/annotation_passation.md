# Passation — Sous-axe 1.1, lots d'annotation et contrôle croisé
Responsable : KONO TCHOUMBA Jordan Julien Claude — mis à jour le 17/12/2026 (livrables J2)

## État d'avancement
| Jour | Livrable | État |
| :--- | :--- | :--- |
| 16 | Décision CVAT / LabelImg | Validé (`docs/decision_outil.md`) : CVAT retenu, LabelImg en repli |
| 16 | Fiche des 4 classes + règles + exemple YOLO | **v1.1 le 17/12** (`docs/guide_annotation.md`) : une boîte par classe, y compris `encadrants` ; confirmation de 1.3 en attente dans JIRA |
| 17 | Registre d'assignation + échantillon contrôlé | Registre du lot60b généré (60 pages, 4 lots, 19 pages doublées), joint à JIRA ; double annotation de LOT01 à faire. Registre réel en attente d'un manifeste complet (`split` renseigné) de 1.1 |
| 18 | Double vérification >= 10 % + taux de corrections | Scripts prêts (`scripts/controle.py`, `scripts/rapport_accord.py`) ; en attente des premiers exports YOLO |
| 19 | Annotations v1 propres + rapport | À faire |
| 20 | Annotations finales + rapport de contrôle | Gabarit prêt (`docs/rapport_controle.md`), à remplir |

## Commandes
1. Registre du vrai manifeste (refuse un `split` vide, exclut illisibles et doublons) : `python scripts/lots.py manifest.csv registre_lots.csv`
2. Registre de lots d'images (lot synthétique) : voir `docs/j2/README_scripts.md`
3. Contrôle de format d'un export : `python scripts/check_yolo_export.py --images IMG --labels EXPORT --classes config/data.yaml`
4. Accord annotateur / contrôleur (IoU >= 0,80) : `python scripts/rapport_accord.py --ref A --other B --classes config/data.yaml --attendu 15 --out accord.md --csv details.csv` (ou `python scripts/controle.py A B` pour un contrôle rapide)
5. Reporter le taux de correction dans `docs/rapport_controle.md`.

## Règles de vigilance
- **Confidentialité :** aucune image réelle de couverture, PDF, annotation issue de données réelles ni registre nominatif ne doit être poussé (voir `.gitignore`).
- **Volume & délais :** cible de 80 à 120 couvertures annotées ; clôture quotidienne GitHub + JIRA avant **20 h 00**.
- **Alignement 1.3 :** vérifier avec TCHAKOENG l'import direct de `config/data.yaml` dans YOLOv8n.
