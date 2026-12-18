# Benchmark OCR sur CPU

Ce document décrit la mesure du temps de calcul de Tesseract et d'EasyOCR sans GPU. Le script est `sous_axe_1_4_extraction/benchmark_ocr.py` ; il écrit `resultats/1_4_extraction/benchmark_ocr.json`.

## 1 Protocole

- Les deux moteurs lisent les mêmes pages, fournies sous forme de PNG déjà rendus à la résolution `dpi_ocr` de `configs/axe1.yaml`.
- Le prétraitement est celui lu dans `resultats/1_4_extraction/pretraitement_decision.json`, la langue et le psm de Tesseract viennent de `configs/axe1.yaml`.
- Une phase d'échauffement (2 pages par défaut) est écartée : elle absorbe le chargement des modèles.
- Chaque page est lue 3 fois par défaut. Le temps retenu pour une page est la médiane de ses répétitions.
- Le temps CPU compte le processus et ses sous-processus, Tesseract compris. Le temps écoulé est enregistré à côté.
- Le nombre de fils est limité par `--coeurs` (2 par défaut). Sous Linux, `taskset -c 0,1` en préfixe fixe les cœurs de façon stricte.
- Un échantillon plus petit que le dossier se tire avec la graine du projet, ce qui donne la même liste à chaque exécution.

## 2 Commande

Depuis `ai-service/axe1` :

```
python -m sous_axe_1_4_extraction.benchmark_ocr --images <dossier_de_pages_png> --coeurs 2 --limite 40
```

Avec les temps du tableau 6 du rapport de l'axe 1 (environ 10 s par page pour EasyOCR), 40 pages et 3 répétitions représentent de l'ordre de 20 minutes pour ce moteur. Réduire `--limite` ou `--repetitions` si le budget est plus court, et le consigner.

## 3 Fichier produit

Tableau 1. Champs de `benchmark_ocr.json`.

| Champ | Contenu |
|---|---|
| `environnement` | version de Python, plateforme, cœurs logiques, fils demandés, versions de Tesseract et d'OpenCV |
| `protocole` | nombre de pages, répétitions, échauffement, prétraitement, taille médiane des pages en pixels, psm et langue |
| `moteurs.<nom>.cpu_s_par_page` | effectif, moyenne, écart-type et intervalle de confiance à 95 % des temps CPU médians par page |
| `moteurs.<nom>.cpu_s_par_page_mediane` et `_max` | médiane et maximum des temps CPU médians par page |
| `moteurs.<nom>.ecoule_s_par_page` | même synthèse sur le temps écoulé |
| `moteurs.<nom>.dispersion_relative_entre_repetitions` | écart-type divisé par la moyenne des répétitions d'une même page, moyenné sur les pages |

## 4 Procédure commune avec la mesure O5

Deux mesures coexistent : ce benchmark (OCR seul, deux moteurs, pages PNG) et `integration_recette/mesure_temps_cpu.py` (pipeline complet, PDF). Elles ne répondent pas à la même question et leurs chiffres ne se comparent pas directement. Pour qu'elles se recoupent, il faut la même machine, le même nombre de cœurs (consigné dans `environnement`), la même résolution de rendu, le même prétraitement et le même échantillon de documents. L'équipe consigne la procédure arrêtée dans le journal de décisions.

## 5 Limites

Ce document ne contient aucun résultat du projet : le script n'a pas été lancé sur les pages du corpus, absentes de la machine de rédaction. Le harnais de mesure a été vérifié sur trois pages générées, avec Tesseract en langue anglaise, sans portée pour les temps du projet. Les pages synthétiques ne reproduisent pas les scans réels. Toute mesure sur de vrais mémoires reste dans le dossier privé, selon `docs/protocole_donnees_reelles.md`.
