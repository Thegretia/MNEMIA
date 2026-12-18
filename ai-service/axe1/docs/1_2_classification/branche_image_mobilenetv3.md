# Branche image · MobileNetV3 (Axe 1 · 1.2)

Responsable : NOU MEDEM Nerge · Code : `ai-service/axe1/sous_axe_1_2_classification/branche_image_mobilenetv3.py` · Notebook : `ai-service/axe1/notebooks/1_2_mobilenetv3_entrainement.ipynb`

## Rôle
Donner `score_cnn` ∈ [0, 1] = probabilité qu'une page soit une **couverture de mémoire** (1 = mémoire). Evengue le fusionne avec `score_texte` (Kpoumie).

## Principe
- MobileNetV3-Large pré-entraîné sur ImageNet ; **backbone gelé**, une seule couche entraînée : `classifier[3] = Linear(1280, 1)`.
- Entrée : image RGB redimensionnée en 224 x 224, normalisée ImageNet. Augmentation (petite rotation, contraste/luminosité, flou, bruit) **à l'entraînement seulement**.
- Perte : `BCEWithLogitsLoss` avec `pos_weight = n_autre / n_memoire` (classes déséquilibrées).
- Les statistiques BatchNorm restent figées (backbone gelé).

## Choix du checkpoint (sur validation)
1. On ne garde que les époques de précision ≥ 0,7 (garde-fou : un modèle qui répond « mémoire » à tout a un rappel de 1,0).
2. Parmi elles : **meilleur rappel de validation**, puis meilleure précision, puis plus petite perte.
3. Le **seuil** est choisi sur validation : le plus haut seuil qui garde un rappel ≥ 0,90 (`threshold_val`). La fusion d'Evengue peut le recalculer.

## Fichiers produits (`--out`, à garder sur le Drive, hors Git)
`mobilenetv3_cnn.pt` (17 Mo) · `config.json` (taille, normalisation, classes, graine, versions, date, empreintes des splits, métriques) · `curves.csv` / `curves.png` · `scores_val.csv`.
Ne pas pousser les poids sur GitHub sans l'accord du responsable.

## Utilisation
```
pip install -r ai-service/axe1/requirements.txt
python ai-service/axe1/sous_axe_1_2_classification/branche_image_mobilenetv3.py train --index CORPUS_MEM/index.csv --index CORPUS_AUTRE/index.csv --provisional-split --out ../poids_cnn_v0
python ai-service/axe1/sous_axe_1_2_classification/branche_image_mobilenetv3.py train --index ... --train-ids train.txt --val-ids validation.txt --out ../poids_cnn_v0
python ai-service/axe1/sous_axe_1_2_classification/branche_image_mobilenetv3.py predict page.png --weights ../poids_cnn_v0
```
En Python : `image_predict(path, weights_dir)` → float, ou `None` si l'image est absente ou corrompue (le wrapper de Djontu traite la modalité manquante). `predict_batch` ne s'arrête jamais sur une image illisible. `predict_dataset(rows, "score_cnn.csv", weights_dir)` écrit `doc_id,score_cnn`.

## Règles respectées
- Splits par **document** (jamais deux images d'un même doc_id dans deux splits). Les splits de Dassi (`train.txt`, `validation.txt`, un doc_id par ligne ; `.csv` accepté) priment ; le split provisoire n'a **pas de test**.
- `read_split_ids` **refuse tout fichier dont le nom contient « test »** : le test scellé reste fermé jusqu'au 20/12.
- `config.json` contient `test_scelle_utilise: false`. Les empreintes `train_fingerprint` / `val_fingerprint` permettent à Dassi de vérifier l'absence de fuite.
- Données synthétiques uniquement ; aucune vraie page sur Colab, Drive public ou GitHub.

## Ce qui est testé (`pytest tests`)
Métriques, seuil, split sans fuite et stratifié, refus du test scellé, audit des images, entraînement de bout en bout (poids, config, courbes, scores), `image_predict` sur CPU, **lot avec images corrompues/vides/absentes**, un score par `doc_id`, backbone gelé, règle de choix du checkpoint.
Les tests utilisent des poids aléatoires (`pretrained=False`) : ils vérifient le code, pas la performance.

## Mesures faites en préparation (poids aléatoires, CPU)
Inférence : environ 0,05 s par image, loin de la limite de 30 s par page. Performance réelle : à mesurer sur Colab avec les poids ImageNet.

## Limites et décisions à valider
- `Resize((224, 224))` déforme la page A4 (portrait) en carré. À comparer à un redimensionnement avec marges si le rappel est insuffisant (Tchatchouang compare les variantes de prétraitement).
- Un bon score sur des données synthétiques ne garantit pas le même score sur de vrais documents ; le dire dans le rapport.
- Les « autre » doivent inclure des négatifs difficiles (rapports de stage, pages de titre). `autres_provisoires.py` n'en fournit qu'un gabarit, pour tester le code.
