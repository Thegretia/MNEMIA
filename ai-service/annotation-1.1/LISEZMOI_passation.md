# Passation — Sous-axe 1.1, lots d'annotation et contrôle croisé
Responsable : KONO TCHOUMBA Jordan Julien Claude — préparé le 16/12/2026

## État réel
| Jour | Livrable | État |
|---|---|---|
| 16 | Fiche des 4 classes + exemple d'export | Prêts (exemple fait à la main, pas exporté d'un outil) |
| 16 | Décision CVAT / LabelImg | Provisoire : test à faire (docs/decision_outil.md) |
| 17 | Registre d'assignation + échantillon contrôlé | Script prêt ; manifeste requis |
| 18 | Double vérification >= 10 % + taux de corrections | Script prêt ; annotations requises |
| 19 | Annotations v1 propres + rapport | À faire |
| 20 | Annotations finales + rapport de contrôle | Gabarit prêt, à remplir |

## Reprendre le travail
1. HALIMATOU / DASSI fournissent manifest.csv (colonnes document_id, split).
2. `python scripts/lots.py manifest.csv registre_lots.csv`
3. Chaque annotateur exporte en YOLO dans annotations/<NOM>/.
4. Double annotation : `python scripts/controle.py annotations/A annotations/B`
5. Remplir docs/rapport_controle.md.

## Points à trancher par l'équipe
- Volume : le plan Axe 1 vise 80 couvertures (100 à 120 si possible) ; le cahier des charges cite un repli à 300 pages complètes.
- Heure limite : 20 h 00 (plan, interne) ; 23 h 59 (cahier). Suivre 20 h 00.
- Valider avec 1.3 (TCHAKOENG) les règles de docs/guide_annotation.md avant d'annoter en série.
