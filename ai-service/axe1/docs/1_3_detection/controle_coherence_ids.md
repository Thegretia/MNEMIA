# Contrôle de cohérence des doc_id et inventaire final

Auteure : HALIMATOU Sadiya. Tâches des jours 3, 4 et 5 du plan collectif de l'axe 1.

Script : `sous_axe_1_1_corpus/controles/verifier_coherence.py`. Tests : `tests/test_verifier_coherence.py` (10 tests). À lancer depuis `ai-service/axe1`. Chaque commande écrit un rapport JSON (`--rapport`) et sort avec le code 0 si aucune erreur, 1 sinon.

## Jour 3 : dataset de détection (sous-axe 1.3)

```bash
python -m sous_axe_1_1_corpus.controles.verifier_coherence detection \
  --dataset <dossier_yolo> --reference <documents.json> --rapport resultats/1_3_detection/coherence_dataset.json
```

Le dossier contient `images/<split>/` et `labels/<split>/`, ou `images/` et `labels/` sans split (cas du lot témoin). Erreurs signalées : image illisible ou vide, image sans label, label sans image, `doc_id` invalide ou absent du manifeste, image en double, même `doc_id` dans deux splits (fuite), ligne de label qui n'a pas cinq valeurs, classe hors de 0 à 3, valeur hors de [0, 1], boîte de largeur ou hauteur nulle.

## Jour 4 : extraction et catalogue (sous-axe 1.4)

```bash
python -m sous_axe_1_1_corpus.controles.verifier_coherence extraction \
  --extraction <extraction.json> --catalogue <catalogue.csv> --reference <documents.json> \
  --rapport resultats/1_4_extraction/coherence_catalogue.json
```

Erreurs signalées : colonnes du catalogue différentes du contrat, `doc_id` en double ou invalide, extraction sans ligne de catalogue, ligne de catalogue sans extraction (orpheline), `doc_id` absent du manifeste, valeur du catalogue différente de celle de l'extraction (thème, auteurs, encadrants, année, résumé).

## Jour 5 : inventaire final avec SHA-256

Préparer un fichier texte `attendus.txt` avec un chemin relatif par ligne (les lignes qui commencent par `#` sont ignorées), puis :

```bash
python -m sous_axe_1_1_corpus.controles.verifier_coherence inventaire \
  --racine . --attendus attendus.txt --sortie resultats/recette/inventaire_final.csv \
  --sha256sums resultats/recette/inventaire_final.sha256
```

Le CSV donne pour chaque artefact : présent ou non, taille en octets, SHA-256. Un artefact manquant ou vide est une erreur.

## Essai sur les résultats déjà versés

Le lot témoin YOLO (`sous_axe_1_3_detection/format_yolo/lot_temoin`, 5 pages, identifiants `MNM-203001` à `MNM-203005` depuis la nomenclature unique du 18/12) passe le contrôle de détection avec le motif par défaut `^MNM-[0-9]{6}$` : 5 images, 5 labels, 0 erreur (`resultats/1_3_detection/coherence_lot_temoin.json`, relancé le 19/12).

Les 45 `doc_id` de `resultats/1_4_extraction/extraction_validation.json` et ceux de `resultats/1_3_detection/predictions_validation_zones_fixes.json` sont identiques et suivent tous le format `MNM-000000`.

## Limites

- Le dataset de détection et `documents.json` sont dans le dossier de données, hors Git : le contrôle de détection se lance sur la machine ou le Drive qui les contient.
- `catalogue.csv` et `extraction.json` finaux n'existent pas encore dans le dépôt : le contrôle du jour 4 est testé sur des fichiers factices.
- Le script vérifie la cohérence des identifiants et des fichiers, pas la qualité des boîtes ni l'exactitude des champs.

## Revue du 19 décembre 2026

Intégration par `aurelien-sema` : inventaire régénéré sur `axe1/integration` (les 11 artefacts présents ont changé d'empreinte avec la conversion en `MNM-XXXXXX` ; `resultats/catalogue.csv` et `resultats/documents.json` restent attendus et absents, d'où le verdict non valide de `rapport_inventaire.json`, voulu tant que la recette n'a pas produit ces fichiers) ; contrôle du lot témoin relancé au motif `MNM-` ; types annotés pour mypy. L'inventaire est à relancer après chaque modification d'un artefact listé et le jour de la livraison.

