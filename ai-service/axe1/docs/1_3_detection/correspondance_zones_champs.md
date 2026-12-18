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
| `ANNEE` | `annee` | texte | `""` |
| *(aucune zone)* | `resume` | texte | `""` |

`resume` n'a pas de zone : il est copié exactement depuis la section « Résumé »
du PDF natif, sinon il reste vide.

## Règles

1. Le nom de la classe est comparé sans tenir compte de la casse ni des espaces
   autour ; `titre` (chaîne YOLO historique) vaut `THEME`. Toute zone inconnue est
   refusée (`ValueError`).
2. Un champ dont la zone n'est pas détectée reste **vide**, jamais inventé.
3. Cette étape ne normalise rien : le texte lu dans la zone est transmis tel quel.
   La normalisation (titre, auteurs, encadrants, année) est le travail du J4.
4. L'ordre des identifiants numériques des classes n'est pas supposé ici : seul le
   **nom** compte.

## Fichiers

- `sous_axe_1_3_detection/correspondance_zones_champs.py` : table, `champ_pour_zone`,
  `champs_vides`, `appliquer_correspondance`, `verifier_noms_classes`.
- `tests/test_correspondance_zones_champs.py` : 12 tests (pytest).

## Utilisation

Depuis `ai-service/axe1` :
- tests : `python -m pytest tests/test_correspondance_zones_champs.py` ;
- contrôle des noms d'un dataset : `python -m sous_axe_1_3_detection.correspondance_zones_champs sous_axe_1_3_detection/yolo/data.yaml`.

## État de validation (18/12)

- 12 tests réussis.
- Noms des classes confirmés sur les trois fichiers du dépôt : `format_yolo/config/classes.yaml`
  (protocole de TCHAKOENG), `yolo/data.yaml` (chaîne YOLO, `titre` = `THEME`) et
  `annotation/config/data.yaml` (guide de KONO) : 0 zone manquante, 0 inconnue.
- Les classes du contrat JSON (`predictions.json`) sont `THEME`, `AUTEURS`, `ENCADRANTS`,
  `ANNEE` (`commun/contrats.py`, `CLASSES_ZONES`) ; le module vérifie au chargement qu'il
  suit le même ordre.

## Contraintes du plan

- Données synthétiques uniquement, aucune donnée personnelle.
- Le test scellé n'est jamais utilisé.
