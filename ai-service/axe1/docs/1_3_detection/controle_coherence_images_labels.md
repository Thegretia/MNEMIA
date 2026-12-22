# Contrôle de la cohérence des images et labels YOLO (J3)

Tâche de MENEHENOUE Cyrielle, 18/12/2026 : contrôler les dimensions des pages et la cohérence entre images et labels YOLO. Livrable : images alignées aux annotations.

## Ce que fait le contrôle

Module : `sous_axe_1_3_detection/format_yolo/controle_coherence_dataset.py`. Il complète `verifier_export.py` et reprend ses règles de coordonnées par `regles_boites.verifier_fichier` (protocole v1.1 : classes 0 à 3, coordonnées entre 0 et 1, boîte dans l'image, taille minimale, une boîte par classe). Il n'en duplique aucune.

Contrôles ajoutés :

| Contrôle | Erreur bloquante ou avertissement |
|---|---|
| image sans label, label sans image, par split | erreur |
| même nom dans deux splits (fuite) | erreur |
| image illisible | erreur |
| page en paysage (la page de référence est 1240 x 1754, portrait) | erreur |
| proportions éloignées de la référence (plus de 1 %) | avertissement |
| identifiant hors nomenclature : seule `MNM-` + 6 chiffres est admise (suffixe `_pN` toléré) ; `DOC-` et `SYN-MEM-` sont refusés | erreur |
| identifiant absent de `documents.json` (option `--documents`) | erreur |
| document « memoire » avec un `.txt` vide, document « autre » avec des boîtes | erreur |
| page avec une zone absente | avertissement |

## Lancement

Depuis `ai-service/axe1` :

```bash
python -m sous_axe_1_3_detection.format_yolo.controle_coherence_dataset \
  --images <dossier_images> --labels <dossier_labels> \
  --documents <documents.json> \
  --sortie resultats/1_3_detection/controle_coherence_dataset.json
```

Les dossiers peuvent contenir un sous-dossier par split (`train`, `validation`). Code de sortie 1 au moindre écart bloquant. Tests : `tests/test_controle_coherence_dataset.py`.

## Résultat sur le lot de 60 pages

Lot `corpus_lot60` (60 couvertures synthétiques, non versionné). Ses fichiers livrés portent encore des noms `SYN-MEM-0001` à `SYN-MEM-0060`, que le contrôle refuse (60 erreurs `identifiant_hors_convention`). Pour mesurer le reste, le contrôle a été lancé sur une copie de travail renommée en `MNM-000001` à `MNM-000060` :

- 60 images, 60 labels, statut conforme, 0 erreur ;
- toutes les pages mesurent 1240 x 1754 (portrait) ;
- 240 boîtes, soit 60 par classe (theme, auteurs, encadrants, annee).

## Résultat sur le corpus de la chaîne (relance du 21 décembre 2026)

Le contrôle a été relancé à l'intégration sur le jeu YOLO exporté par `donnees_detection.exporter_yolo` (mémoires du développement, identifiants `MNM-`) avec `--documents documents.json` : 226 images et 226 labels (181 en entraînement, 45 en validation), 904 boîtes (226 par classe), 0 erreur, 0 avertissement, statut conforme. C'est ce bilan que contient `resultats/1_3_detection/controle_coherence_dataset.json`. Le lot témoin de 5 pages est aussi conforme (une page sans encadrant, signalée en avertissement comme prévu).

| Entrée | Sortie |
|---|---|
| `images/{train,val}/MNM-XXXXXX.png`, `labels/{train,val}/MNM-XXXXXX.txt`, `documents.json` (facultatif) | bilan JSON sans donnée nominative : effectifs, dimensions, boîtes par classe, erreurs, avertissements, statut |

## Limites

- Le script vérifie le format et la forme, pas la justesse visuelle des boîtes (revue croisée du sous-axe).
