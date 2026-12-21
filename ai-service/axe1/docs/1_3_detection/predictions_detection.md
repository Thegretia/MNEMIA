# Assemblage et validation d'un predictions.json de détection

Tâche de BEBEY Loïc (PR #62). Outil : `sous_axe_1_3_detection/predictions_detection.py`. Tests : `tests/test_predictions_detection.py` (50).

| | Contenu |
|---|---|
| Entrées acceptées | `resultats/1_3_detection/predictions_validation_<détecteur>.json` (`{doc_id: [boîtes]}`, `--resultats`) ; liste de `yolo/predict.py` (`--predict-json`) ; fichiers déjà au contrat (`--entrees`) |
| Référence | `contrats/predictions.schema.json` ; manifeste de la chaîne (`chemins.manifeste`, `MNM-XXXXXX`, dimensions des pages) quand `MNEMIA_AXE1_DONNEES` est défini, sinon `--documents` |
| Jeu attendu | `--ids-attendus`, sinon `--split` ou le champ `jeu` : avec le manifeste de la chaîne, qui n'a pas de champ `split`, la partie est lue dans `decoupage.json` (train = entraînement, val = validation ; le test n'y est jamais lu) |
| Sortie | `predictions.json` au contrat (bloc `detection` par document et par page), rapport JSON facultatif (`--rapport-json`), code 0 sans erreur |

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
python -m sous_axe_1_3_detection.predictions_detection assembler \
  --resultats resultats/1_3_detection/predictions_validation_heuristique.json \
  --methode repli --jeu validation --modele detection=heuristique --sortie /tmp/predictions_detection.json
python -m sous_axe_1_3_detection.predictions_detection valider --predictions /tmp/predictions_detection.json
```

Essai du 19/12 sur la validation (heuristique) : 45 entrées, 45 documents appariés sur 490, 0 orphelin, 45 mémoires sur 45 couverts, 178 boîtes ; un avertissement de convention (coordonnées non entières, à arrondir avec `--arrondir` pour la livraison).

Intégration (aurelien-sema, 19/12) : le manifeste par défaut n'est plus `data/documents.json` à la racine du dépôt, hors de l'axe, mais celui de la chaîne ; jeu attendu lu dans `decoupage.json` ; types annotés pour mypy ; test importé comme module du paquet.
