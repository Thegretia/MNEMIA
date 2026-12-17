# Contribuer à l'axe 1

Ces règles valent pour tout le travail de l'axe 1 dans `ai-service/`. La branche d'intégration de l'axe est `axe1/integration`. Personne ne pousse directement sur `axe1/integration` ni sur `main`.

## 1 Branches

- Nom : `axe1/<sous-axe>-<nom>-<sujet>`, en minuscules, sans accent ni espace. Exemple : `axe1/1.2-kpoumie-gru`.
- Toujours partir de la dernière version de `axe1/integration` :

```bash
git fetch origin
git switch -c axe1/1.2-kpoumie-gru origin/axe1/integration
```

- Une branche par tâche du plan. Mettre la branche à jour par `git merge origin/axe1/integration`, jamais par `rebase` d'une branche déjà poussée ni par `push --force`.

## 2 Commits

Format : `type(1.x): message`, au présent, en français.

| Type | Usage |
|---|---|
| `feat` | nouvelle fonction ou nouveau script |
| `fix` | correction d'un défaut |
| `docs` | documentation seule |
| `test` | tests seuls |
| `refactor` | réorganisation sans changement de comportement |
| `chore` | outillage, dépendances, configuration |

Exemple : `feat(1.2): ajoute la branche GRU sur le texte natif`. Un commit fait une seule chose. L'auteur du commit est la personne qui a fait le travail : la note de contribution individuelle se lit dans `git log`.

## 3 Pull requests

- Une pull request par tâche, vers `axe1/integration`.
- Utiliser le modèle de l'axe : copier le contenu de `.github/PULL_REQUEST_TEMPLATE/axe1.md` dans la description. Quand ce fichier sera aussi sur `main` (GitHub ne lit les modèles que sur la branche par défaut), il suffira d'ajouter `&template=axe1.md` à l'adresse de création de la pull request.
- Relecture et validation par `@aurelien-sema`, responsable technique de l'axe. Les relecteurs de chaque sous-axe sont dans `.github/CODEOWNERS`.
- La CI de l'axe (`ruff check .` et `python -m pytest -q`) doit être verte avant la relecture.
- Fusion par « Create a merge commit » pour garder les commits et leurs auteurs.

## 4 Où ranger quoi

Tous les chemins sont relatifs à `ai-service/axe1/`.

| Contenu | Emplacement |
|---|---|
| Code | `sous_axe_1_x_<nom>/` (un sous-dossier par thème si besoin, avec un `__init__.py`) |
| Rapport, protocole, mode d'emploi | `docs/1_x_<nom>/`, puis une ligne dans `docs/README.md` |
| Sortie de script (métriques, CSV, JSON) | `resultats/1_x_<nom>/` |
| Notebook | `notebooks/`, nom préfixé par le sous-axe : `1_2_<sujet>.ipynb` |
| Test | `tests/test_<module>.py` ; petits fichiers factices dans `tests/fixtures/` |
| Configuration | `configs/` |
| Schéma d'un fichier d'échange | `contrats/` |

Le code se lance depuis `ai-service/axe1`, de préférence avec `python -m <paquet>.<module>`. Pas de `sys.path.insert` dans les tests : `tests/conftest.py` rend les paquets de l'axe importables.

## 5 CHANGELOG

Chaque pull request ajoute au moins une ligne dans la section « Non publié » de `CHANGELOG.md` (rubrique Ajouté, Modifié ou Supprimé), avec le sous-axe et le nom de la branche.

## 6 Données et test scellé

- Aucune donnée réelle, aucun nom de personne, aucune adresse électronique, aucun secret dans Git, y compris dans les noms de fichiers, les journaux et les sorties de notebooks.
- Les vrais documents restent dans le dossier `MNEMIA_AXE1_DONNEES` ou sur un Drive privé.
- Le test scellé n'est jamais ouvert, lu ni modifié. Le dossier `sous_axe_1_1_corpus/scelle/` n'est relu que par le responsable technique.
- Les poids et les métriques sont produits par un script versionné, jamais saisis à la main.
- Les règles de décision (`docs/regles_decision.md`) sont écrites et commitées avant les mesures qu'elles concernent.

## 7 Poids et gros fichiers

- Jamais de fichier de plus de 5 Mo dans Git.
- Les poids lourds sont publiés en Release GitHub, avec leur empreinte SHA-256 consignée dans `resultats/`.

## 8 Rythme quotidien

- Pousser son travail avant 20 h chaque jour, même incomplet, sur sa propre branche.
- Écrire le compte rendu quotidien dans Jira : fait, à faire, blocages, lien de la branche ou de la pull request.

## 9 Avant d'ouvrir une pull request

Depuis `ai-service/axe1` :

```bash
ruff check .
python -m pytest -q
python -m integration_recette.controle_style <fichiers modifiés>
```
