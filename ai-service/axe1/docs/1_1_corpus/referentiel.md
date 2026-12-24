# Référentiel des labels et transcriptions

Tâches J3 à J5 de TSAGUE Nydhelle. Code : `donnees_reelles/controle_referentiel.py`. Dictionnaire des colonnes : `referentiel_dictionnaire.md`. Modèles à copier : `sous_axe_1_1_corpus/annotation/modeles/referentiel_modele.csv` et `journal_ambiguites.csv`. Tests : `tests/test_controle_referentiel.py` (13).

Le référentiel est la vérité terrain des vraies couvertures : ce qui est imprimé, recopié à la main. Sans lui, aucun chiffre d'exactitude ne peut être donné sur les vrais mémoires.

| Entrée | Sortie, toujours dans le dossier privé |
|---|---|
| `referentiel.csv`, une ligne par document, valeurs brutes et normalisées des quatre zones | rapport d'erreurs à l'écran, sans aucune valeur de champ |
| `--labels`, `--manifeste`, `--exclus` (facultatifs) | `referentiel_<version>.csv` et son SHA-256, `referentiel_<version>_resume.md` (seul fichier publiable) |
| `manifeste_prive.csv` de `donnees_reelles.inventaire` | `annotation_a_remplir.csv`, lue par `donnees_reelles.evaluation` |

## Mode d'emploi

1. Copier `referentiel_modele.csv` dans le dossier privé, supprimer les deux lignes d'exemple, saisir une ligne par document. Excel convient (virgule ou point-virgule acceptés).
2. Contrôler jusqu'à 0 erreur : `python -m donnees_reelles.controle_referentiel controler --csv referentiel.csv --manifeste manifeste_prive.csv --labels <labels YOLO>`.
3. Un cas douteux prend le statut `ambigu`, une description, et une ligne dans `journal_ambiguites.csv`.
4. Geler : `python -m donnees_reelles.controle_referentiel figer --csv referentiel.csv --version v1 --prive <dossier privé>`.
5. Produire la feuille de vérité de la mesure réelle : `python -m donnees_reelles.controle_referentiel exporter --csv referentiel.csv --prive <dossier privé>`, puis `python -m donnees_reelles.evaluation --prive <dossier privé> --partie developpement --version <version>`.

## État au 21 décembre 2026

Outil, dictionnaire et modèles livrés ; **aucun référentiel rempli n'a été remis**. Changements à l'intégration : fichiers déplacés de `ai-service/pipeline` vers l'axe ; identifiants `MNM-` seulement, plage réelle vérifiée ; messages d'erreur sans valeur de champ ; commande `exporter`, qui relie le référentiel à l'évaluation déjà écrite par LINAMOU.
