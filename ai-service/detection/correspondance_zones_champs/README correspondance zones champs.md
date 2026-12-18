# Correspondance zones détectées / champs de métadonnées

Axe 1 · Sous-axe 1.3 (J3, 18/12/2026) · Responsable : DONGTSAGUE AYMLE Miguel
Branche de travail : `miguel-correspondance-zones-champs`

## Objectif

Vérifier et documenter le lien entre les noms des quatre classes YOLO et les
champs de métadonnées attendus dans `extraction.json` et `catalogue.csv`.

## Table de correspondance

| Zone (classe YOLO) | Champ | Type | Valeur si absent |
|---|---|---|---|
| `THEME` | `theme` | texte | `""` |
| `AUTEURS` | `auteurs` | liste de textes | `[]` |
| `ENCADRANTS` | `encadrants` | liste de textes | `[]` |
| `ANNEE` | `annee` | entier | vide (`null`) |
| *(aucune zone)* | `resume` | texte | `""` |

`resume` n'a pas de zone : il est copié exactement depuis la section « Résumé »
du PDF natif, sinon il reste vide.

## Règles

1. Le nom de la classe est comparé sans tenir compte de la casse ni des espaces
   autour. Toute zone inconnue est refusée (`ValueError`).
2. Un champ dont la zone n'est pas détectée reste **vide**, jamais inventé.
3. Cette étape ne normalise rien : le texte lu dans la zone est transmis tel quel.
   La normalisation (titre, auteurs, encadrants, année) est le travail du J4.
4. L'ordre des identifiants numériques des classes n'est pas supposé ici : seul le
   **nom** compte.

## Fichiers

- `correspondance_zones_champs.py` : table, `champ_pour_zone`, `champs_vides`,
  `appliquer_correspondance`, `verifier_noms_classes`.
- `test_correspondance_zones_champs.py` : 10 tests unitaires.

## Utilisation

Tests : `python -m unittest -v`

Contrôle des noms de classes du dataset (une fois le YAML disponible) :
`python correspondance_zones_champs.py dataset.yaml`

## État de validation

- Tests unitaires : OK.
- **À faire** : lancer le contrôle sur le vrai YAML du dataset et confirmer les
  noms exacts des classes (voir ci-dessous).

## Dépendances (à compléter par le superviseur)

| Besoin | Responsable (plan) | Où le trouver |
|---|---|---|
| Noms exacts des quatre classes et protocole de boîtes | TCHAKOENG DANDE S. | branche à indiquer |
| YAML du dataset de détection (`names`) | KPOUMIE Amza | branche à indiquer |
| Guide d'annotation THEME/AUTEURS/ENCADRANTS/ANNEE | KONO TCHOUMBA Jordan | branche à indiquer |
| Nom des classes dans `predictions.json` de détection | BEBEY DOUALA Loic | branche à indiquer |

Hypothèse à confirmer : les noms de classes sont exactement `THEME`, `AUTEURS`,
`ENCADRANTS`, `ANNEE`, comme dans le plan collectif.

## Contraintes du plan

- Données synthétiques uniquement, aucune donnée personnelle.
- Le test scellé n'est jamais utilisé.
