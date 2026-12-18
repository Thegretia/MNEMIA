# Lot scanné lisible et paramètres du prétraitement

Ce document explique comment les pages scannées du développement sont classées selon leur lisibilité et où sont écrits les paramètres du prétraitement retenu.

## 1 Définition

Une page scannée est exploitable quand le taux d'erreur de caractères de Tesseract sur cette page, mesuré avec le prétraitement retenu, est au plus de 0,10. Ce seuil est celui de `sous_axe_1_1_corpus/lisibilite.py` (constante `SEUIL_CER_EXPLOITABLE`). Le prétraitement retenu est lu dans `resultats/1_4_extraction/pretraitement_decision.json`.

## 2 Source des mesures

Les deux échantillons de l'expérience de prétraitement (exploration et confirmation) mesurent 133 pages. Depuis le 18/12, `python -m sous_axe_1_1_corpus.mesure_cer_scans --processus 7` mesure toutes les autres pages scannées du développement avec le même protocole (rendu au dpi OCR, Tesseract `fra`, psm 6, variantes « aucun » et retenue) et écrit `resultats/1_1_corpus/cer_scans_developpement.csv`. `lot_lisible.py` prend la mesure des échantillons quand elle existe, sinon celle de ce fichier (colonne `echantillon` : `exploration`, `confirmation` ou `complet`). Une page sans aucune mesure reste `non_evalue`. Le test scellé n'est jamais mesuré.

## 3 Exécution

```
python -m sous_axe_1_1_corpus.lot_lisible
```

Le script lit les CSV déjà versionnés, sans accès aux images. Il écrit :

| Fichier | Contenu |
|---|---|
| `resultats/1_1_corpus/lot_scanne_lisible.csv` | une ligne par page scannée : indicateurs, échantillon, erreur sans prétraitement, erreur avec le prétraitement retenu, statut |
| `resultats/1_1_corpus/parametres_pretraitement.yaml` | prétraitement retenu, écart-type du flou gaussien du fond (constante `SIGMA_FOND` de `commun/pretraitement_image.py`), seuil de lisibilité, effectifs par statut |

Une page mesurée dans les deux échantillons fait échouer le script.

## 4 Résultat

Avant le 18/12, sur 831 pages scannées du développement : 126 exploitables, 7 non exploitables, 698 non évaluées (94,7 % d'exploitables parmi les 133 pages mesurées).

Après la mesure complète du 18/12 (corpus régénéré par `construire_corpus.py`, même sélection ; 14 min sur 7 processus) : **831 pages mesurées sur 831, 813 exploitables (97,8 %), 18 non exploitables, 0 non évaluée**. Erreur de caractères moyenne 0,7 % avec le prétraitement « fond », 12,5 % sans ; 86,6 % des pages seraient exploitables sans prétraitement. Ces chiffres prolongent ceux des échantillons (94,7 % et 86,5 %) et confirment le choix du prétraitement « fond ».

## 5 Limites

La mesure complète porte sur un corpus régénéré : mêmes documents et mêmes pages que celui des échantillons (voir `docs/validation_j1.md`), mais pas les mêmes octets pour les PDF scannés. La netteté n'est pas significativement corrélée à l'erreur sur 133 pages (p = 0,07) : ce résultat n'établit pas l'absence d'effet. Le corpus est synthétique, les résultats ne garantissent rien sur de vrais scans.
