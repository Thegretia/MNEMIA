# Lot scanné lisible et paramètres du prétraitement

Ce document explique comment les pages scannées du développement sont classées selon leur lisibilité et où sont écrits les paramètres du prétraitement retenu.

## 1 Définition

Une page scannée est exploitable quand le taux d'erreur de caractères de Tesseract sur cette page, mesuré avec le prétraitement retenu, est au plus de 0,10. Ce seuil est celui de `sous_axe_1_1_corpus/lisibilite.py` (constante `SEUIL_CER_EXPLOITABLE`). Le prétraitement retenu est lu dans `resultats/1_4_extraction/pretraitement_decision.json`.

## 2 Source des mesures

Le taux d'erreur n'existe que pour les pages des deux échantillons de l'expérience de prétraitement (exploration et confirmation, 133 pages). Les autres pages scannées du développement ont leurs indicateurs de netteté, de contraste et d'inclinaison dans `resultats/1_1_corpus/lisibilite_scans.csv`, mais aucune mesure d'erreur. Elles reçoivent le statut `non_evalue` : elles ne sont pas déclarées lisibles faute de preuve.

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

Sur 831 pages scannées du développement : 126 exploitables, 7 non exploitables, 698 non évaluées. Les 126 et 7 pages évaluées font les 133 pages de la synthèse `lisibilite_synthese.json`, soit 94,7 % de pages exploitables.

## 5 Limites

Les 698 pages non évaluées demandent une exécution de Tesseract sur les images, qui ne sont pas dans le dépôt. La netteté n'est pas significativement corrélée à l'erreur sur 133 pages (p = 0,07) : ce résultat n'établit pas l'absence d'effet. Le corpus est synthétique, les résultats ne garantissent rien sur de vrais scans.
