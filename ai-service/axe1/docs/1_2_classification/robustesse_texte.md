# Robustesse du nettoyage, de la tokenisation et du GRU sur des textes bruités

Tâche J2 (17/12/2026) de MATOUKAM CHOMSEM Mary, reprise le 18/12/2026. Tests : `tests/test_robustesse_texte.py` (22). Mesure : `sous_axe_1_2_classification/robustesse_gru.py`, résultat dans `resultats/1_2_classification/robustesse_gru_v0.6.0.json`.

## 1. Nettoyage et tokenisation : défauts trouvés et corrigés

Les tests ont trouvé deux pertes de mots dans `modeles.normaliser_texte`, le nettoyage réellement utilisé par le GRU et le TF-IDF :

| Entrée | Avant le 18/12 | Après |
|---|---|---|
| `ﬁn d’études` (ligature « fi ») | `n d études` | `fin d études` |
| `mé\u00admoire` (trait d'union conditionnel) | `mé moire` | `mémoire` |

Correction : `normaliser_texte` applique d'abord `normalisation_gru.nettoyer_texte_gru`, les règles de DONTSAGUE qui n'étaient branchées nulle part.

Les tests fixent aussi les comportements suivants :

- les accents décomposés, les majuscules, l'apostrophe typographique, les espaces de largeur nulle, les tabulations et les sauts de ligne donnent les mêmes jetons que la forme propre ;
- un texte absent, vide, blanc ou sans mot donne une séquence de zéros ;
- un mot inconnu donne le jeton 1, et les séquences sont tronquées à la longueur fixée ;
- le bruit d'OCR laisse intacts les mots lisibles ;
- les mots discriminants (mémoire, présenté, encadreur, soutenu, etc.) ne sont jamais effacés ;
- le tokenizer est déterministe et restaurable.

Limite voulue : une césure en fin de ligne (`mé-\nmoire`) reste en deux mots, car la recoller serait une correction de mot, que la règle conservatrice interdit.

## 2. Stabilité du score du GRU sous bruit injecté

Le GRU v0.6.0 (`branche_gru.md`) note les 98 documents de validation sur des textes abîmés, avec une graine de bruit fixe (20261218). Seuil 0,5.

| Perturbation | AUC | Rappel | Précision | Décisions changées | Écart moyen du score |
|---|---|---|---|---|---|
| Aucune | 1,000 | 1,000 | 1,000 | 0 | 0 |
| 2 % de caractères remplacés | 1,000 | 1,000 | 1,000 | 0 | 0,0006 |
| 5 % | 1,000 | 1,000 | 1,000 | 0 | 0,005 |
| 10 % | 1,000 | 1,000 | 1,000 | 0 | 0,035 |
| 20 % | 0,997 | 0,933 | 0,977 | 4 | 0,183 |
| 10 % des mots supprimés | 1,000 | 1,000 | 1,000 | 0 | 0,0006 |
| 30 % des mots supprimés | 1,000 | 0,978 | 1,000 | 1 | 0,007 |
| Moitié du texte seulement | 1,000 | 0,911 | 1,000 | 4 | 0,069 |
| Premier quart seulement | 0,997 | **0,578** | 1,000 | 19 | 0,229 |
| Majuscules, sans accents | 1,000 | 1,000 | 1,000 | 0 | 0,006 |

## Lecture

- Le GRU tient jusqu'à 10 % d'erreurs de caractères, soit bien plus que le CER mesuré sur les scans du corpus (0,7 % en moyenne, `lot_scanne_lisible.md`), et jusqu'à 30 % de mots perdus.
- **Le point faible est le texte incomplet** : avec seulement le premier quart du texte, le rappel tombe à 0,58, sous l'objectif O1 de 0,85, alors que la précision reste à 1,0. Pour ces 19 mémoires sur 45, le premier quart du texte (l'en-tête de l'établissement et le début du titre) ne suffit pas à les reconnaître : un texte coupé fait rater des mémoires. Conséquence pour la chaîne : un document dont on ne lit qu'une partie de la couverture doit être traité comme un texte peu fiable. La règle actuelle (moins de 20 caractères = image seule) ne couvre pas ce cas. Piste pour J3 : exiger une longueur minimale plus élevée, ou envoyer en vérification les textes courts classés « autre ».
