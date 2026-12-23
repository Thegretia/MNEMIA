# Branche image · MobileNetV3 (Axe 1 · 1.2)

## Mise à jour du 18/12 : corpus de la chaîne et protocole commun

**Statut** : hors chaîne pour l'instant (la v0.5.0 utilise `pixels_lr`, la variante désignée est `mobilenetv3_std_aug`).
La branche lit maintenant le même corpus que la chaîne et se mesure avec le même protocole.

| | Valeur |
|---|---|
| Entrée | page 1 de chaque document du développement (`rows_from_corpus` : identifiants `MNM-XXXXXX`, pli 0 = validation) |
| Sortie `train` | `mobilenetv3_cnn.pt`, `config.json` (taille, augmentation, époque, seuil), `scores_val.csv` (`doc_id, label, score_cnn`) |
| Sortie `cv` | `hors_pli.json` (`{graine: {doc_id: score}}`, format de `probabilites_hors_pli.json`), `metriques.json` |
| Réglage retenu par NOUMEDEM | portrait 320 x 224, pas d'augmentation, 2 derniers blocs dégelés, lr 3e-4 (`REGLAGE_PORTRAIT_DEGEL2`) |
| Choix du checkpoint | meilleure AUC de validation (branche `noumedem-entrainement-mnm`, fusionnée le 18/12) |

```
python -m sous_axe_1_2_classification.branche_image_mobilenetv3 train --corpus --portrait --no-augment \
    --unfreeze-last 2 --lr 3e-4 --epochs 30 --out <dossier privé>
python -m sous_axe_1_2_classification.branche_image_mobilenetv3 cv --portrait --no-augment \
    --unfreeze-last 2 --lr 3e-4 --epochs 21 --out <dossier privé>
```

`cv` reproduit le protocole de `experiences.py` : chaque pli est prédit par un modèle entraîné sur les quatre
autres, graines 11, 22 et 33, nombre d'époques fixé d'avance. Le tronc gelé est calculé une fois par page,
ce qui rend la mesure faisable sur CPU.

**Comparaison au pli 0** (`resultats/1_2_classification/comparaison_pli0_branches_image.json`) :

| Branche | AUC pli 0 | Époque choisie sur le pli 0 |
|---|---|---|
| NOUMEDEM, portrait + 2 blocs dégelés | 0,930 | oui (estimation optimiste) |
| `pixels_lr` (v0.5.0) | 0,846 | non |
| `mobilenetv3_std_aug` (désignée) | 0,836 (0,806 à 0,883 selon la graine) | non |
| `mobilenetv3` d'origine | 0,537 | non |

L'écart de 0,09 est grand, mais l'époque de NOUMEDEM a été choisie sur le pli qui sert à la mesurer.
La décision se prendra sur `cv` (5 plis x 3 graines, 21 époques fixées). Si la branche gagne, elle entre dans
`modeles.FABRIQUES` avec un cache d'images RVB 320 x 224, puis dans le gel v0.6.0.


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
En Python : `image_predict(path, weights_dir)` renvoie un float, ou `None` si l'image est absente ou corrompue (le wrapper de Djontu traite la modalité manquante). `predict_batch` ne s'arrête jamais sur une image illisible. `predict_dataset(rows, "score_cnn.csv", weights_dir)` écrit `doc_id,score_cnn`.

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
