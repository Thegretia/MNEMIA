# Passation — Sous-axe 1.1, lots d'annotation et contrôle croisé
Responsable : KONO TCHOUMBA Jordan Julien Claude — mis à jour le 16/12/2026 (clôture J1)

## État d'avancement (J1 — 16/12/2026)
| Jour | Livrable | État |
| :--- | :--- | :--- |
| 16 | Décision CVAT / LabelImg | Validé (`docs/decision_outil.md`) : CVAT retenu, LabelImg en repli |
| 16 | Fiche des 4 classes + règles + exemple YOLO | Validé (`docs/guide_annotation.md`, `config/classes.txt`, `config/data.yaml`) |
| 17 | Registre d'assignation + échantillon contrôlé | Script prêt (`scripts/lots.py`) ; en attente de `manifest.csv` (1.1) |
| 18 | Double vérification >= 10 % + taux de corrections | Script prêt (`scripts/controle.py`) ; en attente des premiers exports YOLO |
| 19 | Annotations v1 propres + rapport | À faire |
| 20 | Annotations finales + rapport de contrôle | Gabarit prêt (`docs/rapport_controle.md`), à remplir |

## Commandes d'exécution et de vérification
1. **Générer le registre de répartition des lots (dès réception de `manifest.csv`) :**
   ```bash
   python scripts/lots.py manifest.csv registre_lots.csv
   ```
2. **Contrôler les exports YOLO et la double annotation (IoU >= 0,80) :**
   ```bash
   python scripts/controle.py annotations/A annotations/B
   ```
3. **Consigner les métriques :** reporter le taux de correction dans `docs/rapport_controle.md`.

## Règles de vigilance rappelées à l'équipe
- **Confidentialité :** aucune image réelle de couverture, PDF ou annotation issue de données réelles ne doit être poussée sur GitHub.
- **Volume & délais :** cible de 80 à 120 couvertures annotées ; clôture quotidienne GitHub + JIRA avant **20 h 00**.
- **Alignement 1.3 :** vérifier avec TCHAKOENG DANDE Sosthene Franky l'import direct du `config/data.yaml` dans YOLOv8n.
