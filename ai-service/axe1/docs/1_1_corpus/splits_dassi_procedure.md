# Procédure de création des splits et de scellement du test

**Projet :** MNEMIA : Axe 1, sous-axe 1.1  
**Responsable :** DASSI Riostelle  
**Date de référence :** 16 décembre 2026

## 1. Objectif

Séparer le corpus synthétique en trois ensembles indépendants. Aucun document ou élément apparenté ne doit apparaître dans plusieurs ensembles. Le test reste fermé pendant l'entraînement et le réglage ; son ouverture est réservée à la recette finale du 20 décembre, avec validation du responsable technique.

## 2. Répartition cible

Les proportions sont celles de `configs/axe1.yaml` (section `decoupage`), modifiables par option :

| Ensemble | Part | Fonction |
|---|---:|---|
| Test scellé | 15 % du total (`proportion_test_scelle`) | Évaluation finale uniquement |
| Validation | 20 % du développement (`proportion_validation`), soit environ 17 % du total | Réglage des paramètres, seuils et checkpoints |
| Entraînement | le reste, environ 68 % | Apprentissage des modèles |

La proposition initiale de 70 / 10 / 20 s'obtient avec `--part-test 0.2 --part-validation 0.125`. Les proportions
peuvent varier légèrement pour préserver l'indépendance des groupes.

## 3. Prévention des fuites

1. Attribuer un `doc_id` unique et stable à chaque document.
2. Attribuer un `group_id` commun aux documents issus d'une même source, famille ou génération synthétique.
3. Garder toutes les pages, images, variantes et transcriptions d'un document dans le même split.
4. Répartir les groupes, pas les pages individuellement.
5. Rechercher les doublons exacts par SHA-256 avant la séparation.
6. Ajuster les normalisations et vocabulaires à partir du train uniquement.
7. Utiliser la validation pour les choix de modèles et le réglage des seuils.
8. Ne jamais entraîner ni régler un modèle avec le test.
9. Ne pas déplacer des exemples du test après consultation des résultats.

## 4. Manifeste attendu

Le `documents.json` du contrat de l'axe 1 (`commun/contrats.py`), tel que l'écrit `construire_corpus.py` :
identifiants `MNM-XXXXXX`, champ `groupe` commun aux documents apparentés, `fichier` (PDF) et `pages` (images).
Les fichiers rattachés à un document sont son PDF et ses images de pages ; les chemins sont relatifs à la racine
des données (`MNEMIA_AXE1_DONNEES`). L'ancien format `[{doc_id, label, group_id, files}]` reste accepté, avec des
identifiants `MNM-XXXXXX`.

Une copie exacte d'un fichier entre deux documents est admise s'ils sont dans le même groupe (doublon injecté et
regroupé) ; entre deux groupes, le découpage est refusé.

## 5. Exécution

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
python -m sous_axe_1_1_corpus.splits_dassi.generer_splits_mnemia \
    --manifest $MNEMIA_AXE1_DONNEES/corpus/manifest/documents.json --out <dossier privé>
```

Le dossier de sortie doit être hors du dépôt Git : le script refuse un dossier du dépôt. Le script vérifie les
identifiants, les chemins, les fichiers manquants, les copies exactes et les recouvrements entre ensembles.

## 6. Artefacts produits

| Fichier | Description |
|---|---|
| `entrainement.txt` | Identifiants des documents d'entraînement |
| `validation.txt` | Identifiants des documents de validation |
| `test.txt` | Identifiants du test, accès restreint |
| `splits.json` | Graine, proportions, effectifs et listes |
| `test_scelle.tar` | Archive tar déterministe du test : `manifest/documents.json` et fichiers (même format que `decoupage.py`) |
| `test_scelle.sha256` | Empreinte de l'archive, format `sha256sum` |
| `audit_splits.json` | Effectifs par classe et par groupe, contrôles, empreinte (aucun identifiant) |

## 7. Scellement et accès

- Conserver `test_scelle.tar` hors du dépôt GitHub.
- Ne pas extraire ni consulter le test avant l'autorisation de recette.
- Limiter l'accès aux personnes autorisées.
- Vérifier SHA-256 avant l'ouverture autorisée.
- En cas d'empreinte différente après transfert, suspendre l'utilisation et rechercher la cause.

**Limite :** le script produit une archive tar non chiffrée. Le scellement dépend donc des permissions, du stockage séparé et du respect du protocole. Ajouter un chiffrement seulement avec un outil validé par l'équipe et une clé conservée séparément.

## 8. Critères de validation

- [ ] Chaque `doc_id` apparaît dans un seul split.
- [ ] Aucun `group_id` n'est partagé entre les splits.
- [ ] Tous les documents sont affectés une fois et une seule.
- [ ] Aucun doublon exact n'est détecté entre documents distincts.
- [ ] Les classes `memoire` et `autre` sont présentes.
- [ ] L'archive test est créée et son SHA-256 enregistré.
- [ ] Le test reste fermé jusqu'à la recette finale autorisée.

## 9. Référence au plan collectif

Le plan MNEMIA, pages 1 à 2, demande un corpus synthétique, un manifeste, des annotations, des splits, un test scellé et SHA-256 ; il attribue ce livrable à DASSI Riostelle. Les pages 3 à 6 maintiennent le test fermé pendant l'entraînement et le réglage. La page 7 réserve son ouverture à la recette finale du 20 décembre, avec validation du responsable technique.

## 10. Place dans la chaîne et état au 18 décembre 2026

Le corpus synthétique de la version v0.5.0 a été découpé par `sous_axe_1_1_corpus/decoupage.py` (test scellé de
82 documents, 5 plis de validation croisée). Cet outil sert à découper un nouveau corpus complet, réel ou
synthétique régénéré, avec les mêmes entrées et le même format de scellement.

Essai du 18/12 sur les 490 documents du développement (le test scellé n'est pas lu) : 336 en entraînement,
84 en validation, 70 en test, chaque classe présente partout, aucun recouvrement de documents ni de groupes,
archive reproductible à l'octet (`resultats/1_1_corpus/splits_dassi_essai_developpement.json`, sans identifiant).
Tests : `tests/test_splits_dassi.py` (9).
