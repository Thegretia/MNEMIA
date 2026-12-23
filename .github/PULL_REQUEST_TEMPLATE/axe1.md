<!--
Modèle de pull request de l'Axe 1 (données et IA).
Pour l'utiliser, ajouter ?template=axe1.md à l'adresse de création de la PR.
Cible : la branche d'intégration de l'axe (axe1/integration), jamais main.
-->

## Sous-axe et tâche

- Sous-axe : 1.1 / 1.2 / 1.3 / 1.4 <!-- garder le bon -->
- Tâche du plan :

## Quoi et pourquoi

<!-- Deux ou trois phrases : ce qui change et la raison. -->

## Fichiers touchés

<!-- Liste courte. Code dans sous_axe_1_x/, rapport dans docs/1_x/, sortie de script dans resultats/1_x/. -->

-

## Comment tester

Depuis `ai-service/axe1` :

```bash
python -m pytest -q tests/<fichier_de_test>.py
```

## Preuve

- Sortie des tests (coller les dernières lignes) :

```text

```

- Métrique obtenue et fichier de `resultats/` qui la contient :

## Vérifications

- [ ] Tests ajoutés ou mis à jour, et verts (`python -m pytest -q`)
- [ ] `ruff check .` sans erreur
- [ ] Aucune donnée réelle, nominative ou secrète
- [ ] Aucun fichier de plus de 5 Mo
- [ ] Schémas de `contrats/` respectés
- [ ] Ligne ajoutée au `CHANGELOG.md` de l'axe
- [ ] Test scellé non utilisé
