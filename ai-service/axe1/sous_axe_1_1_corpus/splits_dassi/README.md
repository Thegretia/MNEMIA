# MNEMIA — Splits du corpus et test scellé

Ce dépôt documente la séparation du corpus synthétique en train, validation et test, les contrôles anti-fuite et le scellement du test.

## Arborescence
```text
MNEMIA_splits_github/
├── README.md
├── .gitignore
├── docs/
│   ├── procedure_splits_test_scelle.md
│   └── checklist_validation.md
├── manifest/
│   └── documents.example.json
└── scripts/
    └── generer_splits_mnemia.py
```

## Répartition cible

| Ensemble | Part cible | Utilisation |
|---|---:|---|
| Train | 70 % | Apprentissage |
| Validation | 10 % | Réglage et choix des seuils |
| Test scellé | 20 % | Évaluation finale autorisée |

Les proportions sont des cibles. La séparation par groupes indépendants prime sur les pourcentages exacts.

## Installation et exécution

```bash
python -m pip install scikit-learn
```

Copier `manifest/documents.example.json` vers `manifest/documents.json`, remplacer les exemples par les documents réels, puis lancer depuis la racine :

```bash
python scripts/generer_splits_mnemia.py --manifest manifest/documents.json --root . --out artefacts_splits
```

Le manifeste doit contenir `doc_id`, `label`, `group_id` et `files`. Tous les éléments apparentés (PDF, pages, images, variantes et transcriptions) doivent partager le même `group_id`.

## Sécurité GitHub

Ne pas pousser le corpus, le manifeste réel, les listes contenant les identifiants du test ou l'archive `TEST_SCELLE.zip` dans un dépôt public. Le dossier généré est ignoré par Git. Conserver l'archive hors du dépôt, dans un emplacement à accès restreint.

Le ZIP standard n'est pas chiffré : le scellement repose sur le contrôle d'accès, le stockage séparé et l'interdiction d'ouverture avant la recette autorisée.

## État du livrable

La documentation et le script sont prêts. Les vrais splits, l'archive test et leurs empreintes ne peuvent être générés qu'avec le corpus synthétique et son manifeste complet. Aucun résultat ni hash n'est inventé.
