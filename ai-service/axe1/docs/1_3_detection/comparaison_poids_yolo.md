# Comparaison des poids YOLOv8n et de l'heuristique, d'un domaine à l'autre

Trois détecteurs, deux domaines. Commande : `python -m sous_axe_1_3_detection.diagnostic_zones`. Résultats : `resultats/1_3_detection/comparaison_poids_yolo.json` et `resultats/1_3_detection/yolov8n_synthetique/bilan.json`.

| Détecteur | Entraîné sur | mAP@0,5, 45 couvertures synthétiques de la chaîne | mAP@0,5, vraies pages |
|---|---|---|---|
| Heuristique de mise en page | aucun entraînement | 0,974 | non mesurée |
| YOLOv8n de TCHATCHOUANG | 200 pages de son générateur | 0,395 | 0,074 (32 pages jamais vues) |
| YOLOv8n de TCHAKOENG | 155 pages, vraies et fictives | 0,371 | 0,969 (27 pages de validation, dont 17 vraies) |

Devenir des 180 zones synthétiques :

| Détecteur | Trouvée | Autre classe | Mal placée | Aucune boîte |
|---|---|---|---|---|
| Heuristique | 176 | 0 | 1 | 3 |
| TCHATCHOUANG | 96 | 44 | 27 | 13 |
| TCHAKOENG | 77 | 4 | 68 | 31 |

## Lecture

1. **Chaque détecteur appris ne vaut que dans son domaine.** Le modèle appris sur un générateur passe de 1,000 à 0,395 de mAP sur un autre générateur et presque tout sur de vraies pages. Un score obtenu sur des pages synthétiques ne prédit donc rien pour de vrais mémoires.
2. **Le modèle de TCHAKOENG se trompe surtout de cadrage** (68 zones mal placées, 4 seulement sous un autre nom) : sur ANNEE, 32 zones sur 45 sont repérées avec un cadre différent de la convention synthétique. La lecture peut rester juste malgré un IoU inférieur à 0,5.
3. **La mesure qui manque** : les trois détecteurs sur les mêmes vraies pages. Le lot de 32 pages annotées par TCHATCHOUANG convient, après retrait des documents que TCHAKOENG a utilisés (comparaison des SHA-256 des PDF). Commande, à lancer là où se trouvent les pages :

```bash
python -m sous_axe_1_3_detection.diagnostic_zones --images reel/mesure_final/images/val --labels reel/mesure_final/labels/val \
    --poids best.pt --taille-image 960 --sortie bilan_32_pages.json
```

## Méthodes reprises dans la chaîne

- `diagnostic_zones.py` : les quatre catégories de l'étape 24 du notebook, avec l'AP de l'axe.
- `format_yolo/resserrage_boites.py` : resserrage d'une boîte tracée à la main sur son texte et règle « une boîte par zone encadrants » (étapes 18 à 20), pour les prochaines annotations.
