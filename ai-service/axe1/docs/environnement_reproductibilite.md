# Environnement et reproductibilité des essais

Tâche J2 (17/12/2026) de NGETCHOU Ivana, reprise le 18/12/2026. Outil : `integration_recette/verifier_environnement.py`, tests : `tests/test_verifier_environnement.py`.

## Ce que l'outil vérifie

```bash
cd ai-service/axe1
python -m integration_recette.verifier_environnement --sortie environnement.json   # --strict : échec si une version diffère
```

| Contrôle | Règle | Échec |
|---|---|---|
| Versions | Chaque paquet épinglé dans `requirements.txt` comparé à la version installée (suffixe local `+cpu` ignoré) | avec `--strict` seulement |
| Conflits racine/axe | Même paquet épinglé à deux versions dans `requirements.txt` de la racine et de l'axe ; plusieurs paquets OpenCV déclarés ou installés | signalé, jamais bloquant (la racine n'appartient pas à l'axe) |
| Matériel | Python, système, nombre de processeurs, GPU vu par PyTorch, fils PyTorch, version de Tesseract | informatif |
| Reproductibilité | Deux entraînements du GRU de l'axe avec la même graine rendent exactement les mêmes scores ; une autre graine rend des scores différents | toujours bloquant |

Les graines passent toutes par `commun/graines.py` (`fixer_graines`) : Python, NumPy, PyTorch, et `torch.use_deterministic_algorithms(True, warn_only=True)`. Les graines des essais sont dans `configs/axe1.yaml` (`classification.graines`, `detection.graines_yolo`, `projet.graine_globale`). Le journal des expériences est `resultats/1_2_classification/executions.csv` (une ligne par protocole, modèle, graine et pli, avec les temps).

## Mesure du 18/12 (espace de travail de Claude, CPU, sans GPU)

- Python 3.13.18, torch 2.15.0 (épinglé 2.14.1), pas de GPU : l'axe n'en demande aucun (roues CPU).
- Versions : 11 paquets sur 25 conformes. Les écarts sont des versions mineures voisines, sauf `types-PyYAML` absent. La suite de tests passe avec ces versions.
- Reproductibilité : même graine, écart maximal 0,0 ; autre graine, scores différents.
- Conflits racine/axe :
  - `pypdf` : 6.17.0 dans l'axe, 7.4.0 à la racine. **Résolu dans l'axe** : épinglage passé à 7.4.0 après exécution des tests qui touchent `pypdf` (92 tests verts).
  - OpenCV : `opencv-python` à la racine, `opencv-python-headless` dans l'axe. Les deux installent le même module `cv2` ; selon l'ordre d'installation, l'un écrase l'autre. **Non résolu** : la racine relève de l'équipe du dépôt. Recommandation : n'installer que `opencv-python-headless` sur les serveurs et dans la CI (aucune fenêtre graphique n'est ouverte par l'axe).

## À faire sur chaque machine qui entraîne

Lancer l'outil avec `--sortie` avant une série d'essais et joindre le JSON au journal de la série. Un écart de version majeure (torch, scikit-learn, numpy) invalide la comparaison avec les résultats publiés ; il faut alors relancer la ligne de base sur la même machine.
