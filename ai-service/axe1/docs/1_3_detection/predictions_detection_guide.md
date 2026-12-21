# Assemblage et validation de `predictions.json` (détection)

Tâche : « Assembler `predictions.json` de détection et valider `doc_id` / boîtes / confiance ».

**Périmètre : détection uniquement.** Le fichier de classification est distinct (`docs/1_2_classification/README_validation_predictions_classification.md`) ; une section `classification` dans ce fichier est une erreur.

## 1. Fichiers

| Fichier | Rôle |
|---|---|
| `sous_axe_1_3_detection/predictions_detection.py` | script : sous-commandes `assembler` et `valider` |
| `tests/test_predictions_detection.py` | tests pytest (50) |
| `tests/fixtures/predictions/predictions_detection_valide.json` | fixture conforme au contrat (valeurs fictives) |
| `tests/fixtures/predictions/resultats_detection_brut.json` | extrait réel (2 documents) de `predictions_validation_yolov8n_graine_11.json` |
| `contrats/predictions.schema.json` | schéma de référence du dépôt, **non modifié** |

Dépendance : `jsonschema`.

## 2. Trois formats coexistent

| Source | Format |
|---|---|
| `contrats/predictions.schema.json` (cible) | enveloppe `{version_contrat, modeles, jeu, documents[]}` ; par document `detection{page, methode, boites[{classe, x0, y0, x1, y1, confiance}]}` |
| `resultats/1_3_detection/predictions_validation_*.json` | dict `{doc_id: [{classe, x0, y0, x1, y1, confiance}]}`, sans `page` ni `methode` ; coordonnées et confiances non arrondies ; plusieurs boîtes par classe (candidats pour la courbe mAP) |
| `yolo/predict.py` (`--out`) | liste `[{doc_id, boites[{label, bbox [x, y, w, h], score}], methode_detection, versions}]` : format du CDC §8.3, **pas celui du schéma du dépôt** |

L'assemblage convertit les deux derniers vers le premier. `label` titre / auteurs / encadrants / annee devient THEME / AUTEURS / ENCADRANTS / ANNEE ; `bbox` [x, y, w, h] devient x0, y0, x1, y1 ; `score` devient `confiance` ; `versions.detecteur` devient `modeles.detection`.

## 3. Utilisation

```bash
# convertir un résultat d'évaluation (dict) et le valider
python ai-service/axe1/sous_axe_1_3_detection/predictions_detection.py assembler \
  --resultats ai-service/axe1/resultats/1_3_detection/predictions_validation_yolov8n_graine_11.json \
  --sortie predictions_detection.json --jeu validation --modele detection=yolov8n_graine_11 \
  --documents data/documents.json --ids-attendus data/ids_validation.txt

# convertir une sortie de predict.py
python .../predictions_detection.py assembler --predict-json predictions/predictions.json --sortie ...

# fusionner des fichiers déjà au format du contrat
python .../predictions_detection.py assembler --entrees lot1.json lot2.json --sortie ...

# valider seulement
python .../predictions_detection.py valider --predictions predictions_detection.json --documents data/documents.json --ids-attendus data/ids_validation.txt
```

Options de conversion : `--page` (défaut 1), `--methode` (défaut yolo, pour `--resultats`), `--une-par-classe` (meilleure boîte par classe), `--arrondir` (pixels entiers, confiance à 4 décimales). **Par défaut rien n'est supprimé ni arrondi**, pour garder tous les candidats de la courbe mAP.

Options communes : `--documents`, `--ids-attendus`, `--split`, `--tolerance-px` (défaut 1), `--schema`, `--rapport-json`, `--max-details`. Code de sortie : `0` sans erreur, `1` sinon. Aucun fichier n'est écrit si la conversion échoue. Tests : `pytest ai-service/axe1/tests/test_predictions_detection.py`.

## 4. Contrôles

**Erreurs**
- non-conformité au schéma (version du contrat, motif du `doc_id`, `page`, `classe`, `confiance` dans [0, 1], coordonnées ≥ 0) ;
- section `detection` absente, section `classification` présente ;
- boîte dégénérée (`x1 <= x0` ou `y1 <= y0`) ;
- `confiance` absente (le schéma ne l'exige pas, mais la mAP en a besoin) ;
- détection en double pour un même (`doc_id`, `page`) ;
- `doc_id` absent de `documents.json` (avec suggestion : casse, extension, ancien `DOC-<sha256[:16]>`) ;
- `page` hors de 1..`nb_pages` ; boîte qui dépasse la page (dimensions de `documents.json`) ;
- mémoire du jeu attendu sans détection (seuls les documents `label = memoire` sont attendus).

**Avertissements** (CDC non encodé dans le schéma)
- plusieurs boîtes pour une même classe sur une page (CDC §11.2) ; message unique, avec le nombre de pages et quelques exemples ;
- coordonnées non entières, confiances à plus de 4 décimales (CDC §8.2) ;
- `methode` hors de `yolo` / `repli` ; `modeles` vide ;
- documents sans détection quand aucun jeu attendu n'est défini.

Le rapport affiche aussi le nombre de boîtes par classe et la confiance min / moyenne / max.

## 5. Constats sur le fichier `predictions_validation_yolov8n_graine_11.json`

- 45 documents, 478 boîtes (6 à 20 par document), 4 classes ; tous les `doc_id` suivent le motif `MNM-NNNNNN`.
- Les 45 documents ont plusieurs boîtes pour au moins une classe, et 282 boîtes ont une confiance < 0,05 : c'est une liste de candidats pour la mAP, pas une sortie post-traitée. Ne pas la livrer telle quelle comme sortie opérationnelle (utiliser `--une-par-classe`).
- Aucune boîte dégénérée ni négative. Maximum observé : x1 = 1241, y1 ≈ 1729, soit des pages d'environ 1240 × 1754 px (A4 à 150 dpi), alors que le CDC §4.3 indique 1654 × 2339 px (200 dpi). À confirmer avec les dimensions de `documents.json` ; sinon le contrôle « boîte dans la page » signalera des erreurs.

## 6. Hypothèses et limites

- La conversion suppose une page détectée par document (`--page`, défaut 1 = page de garde) ; `documents.json` donne les dimensions de cette page.
- **Nomenclature retenue : `MNM-XXXXXX`** (motif du schéma, lu par le script). `predict.py` dérive le `doc_id` du nom de fichier : des images nommées autrement (`DOC-<hash>`, `S001`…) donnent des orphelins à la validation. Pour un ancien `DOC-<sha256[:16]>`, le message propose l'`MNM-` correspondant via le `sha256` de `documents.json` ; c'est une aide au diagnostic, pas un second format accepté.
- Le script n'a été exécuté que sur la fixture, l'extrait réel et des cas de test, pas sur le `documents.json` réel ni sur les fichiers `graine_22`, `graine_33`, `heuristique`, `zones_fixes`.
- À traiter par une issue `contrat` : faire écrire par `predict.py` le format du schéma du dépôt (ou l'inverse), rendre `confiance` obligatoire dans le schéma, trancher « une boîte par classe » pour les fichiers d'évaluation.
- Les fonctions utilitaires sont dupliquées avec `sous_axe_1_2_classification/verifier_predictions.py` ; elles pourraient migrer dans `commun/`.
