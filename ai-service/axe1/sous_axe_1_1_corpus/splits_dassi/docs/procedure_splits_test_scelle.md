# Procédure de création des splits et de scellement du test

**Projet :** MNEMIA — Axe 1, sous-axe 1.1  
**Responsable :** DASSI Riostelle  
**Date de référence :** 16 décembre 2026

## 1. Objectif

Séparer le corpus synthétique en trois ensembles indépendants. Aucun document ou élément apparenté ne doit apparaître dans plusieurs ensembles. Le test reste fermé pendant l'entraînement et le réglage ; son ouverture est réservée à la recette finale du 20 décembre, avec validation du responsable technique.

## 2. Répartition cible

| Ensemble | Part cible | Fonction |
|---|---:|---|
| Train | 70 % | Apprentissage des modèles |
| Validation | 10 % | Réglage des paramètres, seuils et checkpoints |
| Test | 20 % | Évaluation finale uniquement |

Les proportions peuvent varier légèrement pour préserver l'indépendance des groupes.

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

Fichier : `manifest/documents.json`.

```json
[
  {
    "doc_id": "DOC_0001",
    "label": "memoire",
    "group_id": "FAMILLE_001",
    "files": ["pdf/DOC_0001.pdf", "pages/DOC_0001/page_001.png"]
  },
  {
    "doc_id": "DOC_0002",
    "label": "autre",
    "group_id": "FAMILLE_002",
    "files": ["pdf/DOC_0002.pdf"]
  }
]
```

Les identifiants et chemins ci-dessus sont des exemples. Renseigner les valeurs réelles du corpus. `group_id` doit regrouper les documents apparentés ; s'il est absent, l'utilisation de `doc_id` comme groupe ne détectera pas les familles liées.

## 5. Exécution

Installer la dépendance :

```bash
python -m pip install scikit-learn
```

Puis lancer :

```bash
python scripts/generer_splits_mnemia.py --manifest manifest/documents.json --root . --out artefacts_splits
```

Le script vérifie les identifiants, chemins, fichiers manquants, doublons exacts et recouvrements entre ensembles. Il génère les listes, l'audit, l'archive test et les sommes de contrôle.

## 6. Artefacts attendus

| Fichier | Description |
|---|---|
| `train.txt` | Identifiants des documents d'entraînement |
| `validation.txt` | Identifiants des documents de validation |
| `test.txt` | Identifiants du test — accès restreint |
| `splits.json` | Répartition, graine et effectifs |
| `TEST_SCELLE.zip` | Archive des fichiers du test |
| `test_manifest.json` | Manifeste interne et empreintes des fichiers |
| `audit_splits.json` | Résultats des contrôles |
| `SHA256SUMS.txt` | Empreintes SHA-256 des artefacts |

## 7. Scellement et accès

- Conserver `TEST_SCELLE.zip` hors du dépôt GitHub.
- Ne pas extraire ni consulter le test avant l'autorisation de recette.
- Limiter l'accès aux personnes autorisées.
- Vérifier SHA-256 avant l'ouverture autorisée.
- En cas d'empreinte différente après transfert, suspendre l'utilisation et rechercher la cause.

**Limite :** le script produit un ZIP standard non chiffré. Le scellement dépend donc des permissions, du stockage séparé et du respect du protocole. Ajouter un chiffrement seulement avec un outil validé par l'équipe et une clé conservée séparément.

## 8. Critères de validation

- [ ] Chaque `doc_id` apparaît dans un seul split.
- [ ] Aucun `group_id` n'est partagé entre les splits.
- [ ] Tous les documents sont affectés une fois et une seule.
- [ ] Aucun doublon exact n'est détecté entre documents distincts.
- [ ] Les classes `memoire` et `autre` sont présentes.
- [ ] L'archive test est créée et son SHA-256 enregistré.
- [ ] Le test reste fermé jusqu'à la recette finale autorisée.

## 9. Référence au plan collectif

Le plan MNEMIA, pages 1–2, demande un corpus synthétique, un manifeste, des annotations, des splits, un test scellé et SHA-256 ; il attribue ce livrable à DASSI Riostelle. Les pages 3–6 maintiennent le test fermé pendant l'entraînement et le réglage. La page 7 réserve son ouverture à la recette finale du 20 décembre, avec validation du responsable technique.

## 10. État

La procédure et le script sont prêts. Les vrais fichiers de split, l'archive et les empreintes doivent être générés à partir du corpus et du manifeste complets. Le PDF de planification ne contient pas ces données : aucun effectif ni hash n'est simulé.
