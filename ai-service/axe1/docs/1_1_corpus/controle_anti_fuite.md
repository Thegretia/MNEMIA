# Contrôle anti-fuite du découpage et du test scellé

Tâche J2 (17/12/2026) de DASSI Riostelle, reprise le 18/12/2026. Outil : `sous_axe_1_1_corpus/controles/verifier_anti_fuite.py`, tests : `tests/test_verifier_anti_fuite.py` (6).

## Commande

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
python -m sous_axe_1_1_corpus.controles.verifier_anti_fuite --sortie resultats/1_1_corpus/anti_fuite_<date>.json
# corpus produit avant le 18/12 : ajouter --purger-caches une fois (voir « Fuite trouvée »)
```

Code de sortie 0 si aucune erreur. L'archive scellée n'est jamais ouverte : les identifiants du test sont déduits de `doublons.json` (les 572 documents) moins le développement.

## Ce qui est vérifié

| Niveau | Contrôle |
|---|---|
| Découpage | Entraînement et validation disjoints ; leur union est exactement le développement ; la validation est le pli 0 ; découpage temporel inclus dans le développement, sans recouvrement |
| Doublons | Aucun groupe de doublons à cheval sur test/développement, sur deux plis, ou sur entraînement/validation (avertissement seulement pour la coupure temporelle) |
| Corpus de travail | `documents.json` égal au développement ; aucune annotation, aucun fichier et aucun cache ne porte un identifiant du test |
| Artefacts publiés | Aucun identifiant du test dans `resultats/` et `modeles_publies/` |
| Scellé | Archive égale à son empreinte de scellement (`SHA256SUMS`) ; comparaison avec l'empreinte publiée ; journal d'ouverture absent |

Pendant l'entraînement, l'accès au test est aussi bloqué dans le code : `donnees.documents_developpement` refuse tout manifeste qui contient un document hors développement, et seul `integration_recette/evaluer_test_scelle.py` ouvre l'archive, une seule fois, avec journal.

## Fuite trouvée et corrigée le 18/12

Le premier passage sur un corpus régénéré a rendu « FUITE OU INCOHERENCE » :

- `caches/signatures_texte_couverture.json` contenait **le texte des 82 couvertures du test**, calculé par `analyse_doublons` avant le scellement et jamais purgé ;
- `caches/doublons_injectes_verite.json` citait 4 identifiants du test.

Aucun script d'entraînement ne lit ces fichiers, et aucun artefact publié ne contenait d'identifiant du test. Mais le texte du test restait lisible dans le dossier de travail, ce que la règle du test scellé interdit. Correction : `decoupage.purger_caches` retire désormais ces entrées au moment du scellement, comme il le faisait déjà pour `complements_generation.json`. Pour un corpus produit avant cette correction, il faut lancer une fois `--purger-caches`.

## Résultat du 18/12 (corpus régénéré dans l'espace de travail de Claude)

`resultats/1_1_corpus/anti_fuite_20261218.json` : **VALIDE**, 0 erreur. 82 documents de test déduits, 490 en développement (392 en entraînement, 98 en validation), 560 groupes pour 572 documents, 48 artefacts publiés examinés.

Un avertissement attendu : l'archive régénérée n'a pas l'empreinte publiée (`055aa314…`). Les dates des PDF sont figées depuis le 18/12, mais l'archive dépend encore des versions des bibliothèques de rendu : 219 965 440 octets ici, 220 200 960 sur l'ordinateur du responsable. Depuis le 19 décembre, la recette se fait sur l'archive rescellée (décision D13 du journal).

## Rescellement du 19/12

L'archive d'origine étant introuvable, le test a été rescellé avec l'archive régénérée sur Colab (décision D13 du journal de décisions). `test_scelle_v1.sha256`, `bilan_decoupage.json` et `fiche_donnees.md` portent la nouvelle empreinte ; l'ancienne reste citée dans le journal et dans `rescellement_20261219.json`. Le résultat du 18/12 ci-dessus compare une archive régénérée à l'ancienne empreinte : il reste exact pour sa date. Le contrôle anti-fuite se rejoue sur les données de Colab avant l'ouverture (`verifier_anti_fuite --sortie anti_fuite_20261219.json`) et son résultat se publie dans `resultats/1_1_corpus/`.
