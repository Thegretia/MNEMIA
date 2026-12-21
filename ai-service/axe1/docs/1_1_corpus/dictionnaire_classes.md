# Dictionnaire des classes et provenance du corpus

**Projet :** MNEMIA · Axe 1, sous-axe 1.1 · Jour 1 (16 décembre 2026)
**Responsable :** TSAGUE TIP Nydhelle
**Statut :** version 1.0 du 18/12/2026. Les points laissés « à confirmer » le 16/12 sont tranchés d'après le code intégré (générateur du corpus, contrats, guide d'annotation 1.1) ; chaque décision cite sa source.

## 1. Colonnes concernées dans `manifest.csv`

| Colonne | Valeurs permises | Rôle |
|---|---|---|
| `document_type` | `memoire`, `autre`, `incertain` (vide tant que non étiqueté) | classe de vérité terrain |
| `source_kind` | `synthetic` pour le corpus d'entraînement ; `real` seulement dans le manifeste privé des vrais mémoires (évaluation, `docs/protocole_donnees_reelles.md`), jamais versionné | provenance |

Les valeurs sont celles contrôlées par `verifier_manifeste.py`. Toute autre valeur est une erreur.

## 2. Définition des classes

| Classe | Définition | Décision du 18/12 (source) |
|---|---|---|
| `memoire` | Document synthétique imitant un mémoire académique ; sa page de garde porte en principe les quatre zones THEME, AUTEURS, ENCADRANTS et ANNEE. | Un mémoire auquel il manque une zone reste un `memoire` : la classe décrit le document, la zone absente donne un champ vide (contrat `extraction.json`) et aucune boîte (guide d'annotation 1.1, champ absent). Sous-type généré : `memoire_master` (`contenu.py`). |
| `autre` | Tout autre document synthétique du corpus : il ne correspond pas à la définition de `memoire`. | Types réellement générés : `rapport_stage`, `polycopie`, `article`, `projet_tutore` (`SOUS_TYPES_AUTRE` de `contenu.py`). Les deux premiers et `projet_tutore` peuvent porter un encadrant : la présence d'un encadrant ne suffit donc pas à faire un mémoire. |
| `incertain` | Statut transitoire pour un document qu'on ne peut pas trancher. **Il doit disparaître avant la création des splits** : le script de splits n'accepte que `memoire` et `autre`. | Tranché par le responsable du sous-axe 1.1, au plus tard avant le découpage. Dans le corpus généré, aucun document n'est `incertain` : le label vient du générateur. |

## 3. Règles d'étiquetage

1. Un seul `document_type` par `document_id`.
2. Des copies exactes (même `document_id`) reçoivent la même classe.
3. L'étiquette vient de la façon dont le document a été généré, pas d'une impression visuelle. Si la génération ne permet pas de décider, le document est `incertain`, puis tranché.
4. Un fichier `illisible`, `protege` ou `fichier_vide` n'est pas étiqueté et n'entre pas dans les splits.
5. Aucune étiquette n'est déduite d'un nom de personne.

## 4. Provenance synthétique

| Élément | Valeur |
|---|---|
| Documents réels ou données personnelles | aucun (règle du corpus) |
| Outil ou méthode de génération | corpus de 572 documents : `sous_axe_1_1_corpus/construire_corpus.py` et `contenu.py` (paquet intégré par LINAMOU) ; couvertures : `generateurs/couvertures_synthetiques.py` (NOUMEDEM) ; lot60b : couvertures v2 rendues puis scans simulés par `generateurs/scans_synthetiques/` (DJONTU) |
| Date de génération | 16 décembre 2026 (corpus et lot60b) |
| Graine aléatoire | `configs/axe1.yaml` (section `corpus` et graine globale) pour le corpus ; `--seed 42` pour les couvertures d'exemple |
| Personne ayant généré chaque lot | voir la ligne « outil » ; l'historique Git de chaque script donne l'auteur |

## 5. Correspondance avec le dépôt des splits

| Manifeste (`manifest.csv`) | Splits (`documents.json`) | Remarque |
|---|---|---|
| `document_id` (forme `MNM-XXXXXX`, depuis le 18/12) | `doc_id` | doivent être identiques |
| `document_type` | `label` | `incertain` est exclu |
| aucune colonne | `groupe` | défini par le découpage : copies et variantes d'un même document partagent un groupe et restent dans la même partie (`decoupage.py`, `decoupage_reel.py`) |
| `split` | sortie du script | rempli après les splits |

## 6. Contrôles avant livraison

Ces contrôles sont automatisés par `tests/test_etiquettes.py` sur un manifeste factice ; sur un vrai lot, lancer `verifier_manifeste.py` puis `enrichir_manifeste.py`.

- [x] `verifier_manifeste.py` donne `Erreurs : 0` sur le manifeste fusionné (test)
- [x] aucun `document_type` vide parmi les fichiers lisibles (test)
- [x] aucun `incertain` restant avant les splits (règle du script de splits)
- [x] `source_kind` vaut `synthetic` dans le corpus d'entraînement
- [x] les deux classes sont présentes dans le corpus de 572 documents (proportion de mémoires 0,5, `configs/axe1.yaml`)
- [ ] relecture par l'équipe en réunion
