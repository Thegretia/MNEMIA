# Compte rendu : benchmark OCR sur CPU (19 décembre 2026, sous-axe `1.4`)

## 1 Tâche demandée

Préparer l'environnement et mesurer le temps de Tesseract et d'EasyOCR sans GPU. Livrable : un benchmark reproductible.

## 2 Ce que contenait déjà le dépôt

Le zip `axe1.zip` contient le travail des jours précédents. Pour cette tâche, il fournissait des briques mais pas le livrable :

| Élément existant | Fichier | Limite pour la tâche |
|---|---|---|
| Interface commune aux deux moteurs | `sous_axe_1_4_extraction/ocr.py` | réutilisée telle quelle |
| Comparaison Tesseract et EasyOCR sur 92 scans | `experiences_extraction.py` (étape `moteurs`) | mesure le temps en passant, avec le corpus complet ; non exécutable sans les données |
| Mesure du temps du pipeline complet (O5) | `integration_recette/mesure_temps_cpu.py` | mesure la chaîne entière, pas les moteurs isolés |
| Dépendances figées | `requirements.txt` | aucun script de vérification de l'installation |

Il manquait donc : un diagnostic d'environnement, un benchmark autonome qui ne dépend pas du corpus réel, et une documentation de reproduction. Ce sont ces trois éléments qui ont été ajoutés ; aucun fichier existant n'est modifié.

## 3 Travail réalisé

1. `environnement_ocr.py` : force le CPU, vérifie le binaire Tesseract, sa version et la langue française, vérifie EasyOCR, PyTorch et les modèles téléchargés, propose un message de correction par problème, accepte `TESSERACT_CMD` pour Windows, peut télécharger les modèles EasyOCR.
2. `benchmark_ocr.py` : génère un jeu de couvertures fictives déterministe, chronomètre les deux moteurs selon le protocole du document `benchmark_ocr.md`, calcule médianes, intervalles de confiance, percentile 95, variabilité entre répétitions, CER, verdict O5 et comparaison appariée, puis écrit JSON, CSV et tableau Markdown.
3. `tests/test_benchmark_ocr.py` : 13 tests (déterminisme du jeu, agrégation, moteur fictif, moteur absent, verdict O5, CPU forcé, Tesseract réel).
4. `docs/1_4_extraction/benchmark_ocr.md` : explication, protocole justifié, mode d'emploi, limites.

## 4 Vérifications faites

| Contrôle | Résultat |
|---|---|
| `pytest tests/test_benchmark_ocr.py` | 13 réussis |
| `ruff check`, `ruff format`, `mypy` sur les fichiers ajoutés | aucune alerte |
| `controle_style` sur les fichiers ajoutés | 0 violation |
| Exécution réelle avec Tesseract 5.3.4 et la langue `fra` | réussie |
| Exécution avec EasyOCR absent | moteur signalé « indisponible », le benchmark continue |

Exécution réelle d'essai (environnement de rédaction, processeur Xeon à 2,1 GHz, 1 fil, 4 pages, 2 répétitions, pages avec rotation et bruit simulés), à titre indicatif seulement :

| Moteur | Mode | Médiane (s) | Max (s) | CER moyen |
|---|---|---|---|---|
| Tesseract | zones | 0,53 | 0,67 | 0,015 |
| Tesseract | page entière | 0,88 | 0,97 | sans objet |

## 5 Ce qui n'a pas été fait ici

- EasyOCR n'a pas pu être installé dans l'environnement de rédaction (espace disque insuffisant pour PyTorch). Son code de mesure est le même que celui de Tesseract et est couvert par un moteur fictif, mais aucun temps EasyOCR n'a été mesuré par ce travail. Les valeurs de référence du dépôt (environ 10,1 s par page contre 0,44 s pour Tesseract) viennent des exécutions antérieures de l'équipe.
- Les chiffres ci-dessus ne sont pas ceux de votre machine. Il faut lancer le benchmark chez vous pour obtenir les chiffres à citer.

## 6 À faire pour terminer la tâche

1. Créer un environnement Python `3.12` ou `3.13`, installer `requirements.txt`, installer Tesseract avec le français.
2. Lancer `python -m sous_axe_1_4_extraction.environnement_ocr --telecharger-easyocr`.
3. Lancer `python -m sous_axe_1_4_extraction.benchmark_ocr` deux fois et comparer les médianes.
4. Lancer `pytest tests/test_benchmark_ocr.py`, `ruff check .`, `mypy .` et `python -m integration_recette.controle_style .`.
5. Pousser sur une branche et coller `benchmark_ocr_cpu.md` dans le compte rendu Jira.

```bash
git checkout -b feat/1-4-benchmark-ocr
git add ai-service/axe1/sous_axe_1_4_extraction/environnement_ocr.py ai-service/axe1/sous_axe_1_4_extraction/benchmark_ocr.py
git add ai-service/axe1/tests/test_benchmark_ocr.py ai-service/axe1/docs/1_4_extraction/benchmark_ocr.md ai-service/axe1/docs/1_4_extraction/compte_rendu_1_4_benchmark_ocr.md
git commit -m "feat: benchmark reproductible Tesseract et EasyOCR sur CPU"
git push -u origin feat/1-4-benchmark-ocr
```

Les fichiers de résultats (`resultats/1_4_extraction/benchmark_ocr_*`) ne contiennent que des agrégats et des identifiants synthétiques : ils peuvent être versionnés. Ligne suggérée pour le tableau du `README.md` : « Benchmark OCR sur CPU | `python -m sous_axe_1_4_extraction.benchmark_ocr` | voir le journal ».
