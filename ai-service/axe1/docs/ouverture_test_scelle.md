# Ouverture du test scellé, procédure de la personne qui exécute

Procédure rédigée par LINAMOU Guy Aristide le 22 décembre 2026, à partir de `plan_evaluation_scellee.md` et de `reference_recette.md` ; répétition générale et sorties mises à jour le même jour. Elle ne remplace pas l'autorisation nominative de LINAMOU Guy Aristide, qui reste une décision personnelle.

## 1 Ce que le script exige

`integration_recette/evaluer_test_scelle.py` refuse de s'exécuter si une de ces conditions manque :

1. la date du jour, fuseau Africa/Douala, est au moins le 20 décembre 2026 ;
2. `--autorise-par` donne le nom du responsable technique ;
3. la version existe au registre avec le statut actif, promue par une personne nommée ;
4. l'archive `scelle/test_scelle_v1.tar` du dossier de données a le SHA-256 publié, `766953742b59c4b78a8e9a5399743b142ead41ea8fec15768d7139129dcfa47f` ;
5. aucun `journal_ouverture.json` n'existe. Ce journal est écrit avant toute lecture de l'archive : un échec en cours d'exécution consomme l'unique ouverture.

### État au 22 décembre 2026

| Condition | État |
|---|---|
| Autorisation nominative | reçue, signée par LINAMOU Guy Aristide le 22 décembre (D22) |
| Version v1.0.0 | validée dans le même document ; la promotion au registre se fait sur le poste d'exécution |
| Archive chiffrée `test_scelle_v1.tar.chiffre` et empreinte `test_scelle_v1.chiffre.sha256` | à recevoir du détenteur |
| Répétition générale | réussie, voir la section 3 |

L'autorisation a été signée avant l'envoi de la répétition générale demandée en section 3. L'ordre prévu est donc inversé ; la sortie est à montrer à LINAMOU Guy Aristide avant l'ouverture.

## 2 Par le détenteur de l'archive (LINAMOU Guy Aristide)

1. Contrôler l'archive du Drive : `sha256sum test_scelle_v1.tar` doit donner l'empreinte ci-dessus. Une archive régénérée sur un autre poste a une autre empreinte et ne peut pas servir.
2. Chiffrer, depuis `ai-service/axe1`, puis vérifier :

```
python -m sous_axe_1_1_corpus.chiffrer_scelle chiffrer --archive test_scelle_v1.tar
python -m sous_axe_1_1_corpus.chiffrer_scelle verifier --chiffre test_scelle_v1.tar.chiffre
```

Le mot de passe (16 caractères au moins) est saisi au clavier, jamais en argument. Commiter la ligne d'empreinte chiffrée, `test_scelle_v1.chiffre.sha256`.
3. Remettre le mot de passe à l'enseignante, par un autre canal que le Drive et la messagerie du projet. S'il est transmis directement à la personne qui exécute, le consigner au journal comme écart.
4. Partager le fichier `.chiffre`, pas le `.tar`.
5. Donner l'autorisation d'ouverture par écrit, après les contrôles de la section 3.

## 3 Contrôles avant autorisation

1. La personne qui exécute a rejoué toute la procédure sur un clone neuf avec des documents de développement, jusqu'à obtenir `predictions.json`, `extraction.json` et `catalogue.csv`, et a envoyé la sortie. Commande : `python -m integration_recette.repetition_generale --memoires 38 --autres 44`. Elle fabrique une fausse archive, la chiffre, la déchiffre, promeut la version dans un registre temporaire, exécute l'évaluation et vérifie le refus d'une seconde ouverture. Bilan : `resultats/recette/repetition_generale.json`.
2. Sur un clone neuf, depuis `ai-service/axe1`, `python -m pip install -r requirements.txt`, puis `python -m ruff check .` et `python -m pytest -q` : aucun test en échec.
3. La version évaluée est v1.0.0, celle de l'autorisation. La version principale du service est v1.2.0 depuis D26 ; l'évaluer aussi demande une nouvelle autorisation.

## 4 Par la personne qui exécute

Dans un clone neuf de `main`, avec `MNEMIA_AXE1_DONNEES` pointant vers le dossier de données, l'archive déchiffrée dans `scelle/` :

```
python -m sous_axe_1_1_corpus.chiffrer_scelle dechiffrer --chiffre test_scelle_v1.tar.chiffre --sortie "$MNEMIA_AXE1_DONNEES/scelle/test_scelle_v1.tar"
python -m integration_recette.boucle_controlee.gerer_registre inscrire-publiee --version v1.0.0
python -m integration_recette.boucle_controlee.gerer_registre promouvoir-initiale --version v1.0.0 --valide-par "Nom de la personne qui valide"
python -m integration_recette.reference_recette controler --version v1.0.0 --sortie resultats/recette/controle_avant_ouverture.json
```

Continuer seulement si le verdict est PRET. Puis, une seule fois :

```
python -m integration_recette.evaluer_test_scelle --autorise-par "Nom du responsable technique" --version v1.0.0
```

Les résultats sont écrits dans `resultats/recette/test_scelle_resultats.json` et le catalogue dans `resultats/recette/catalogue_test_scelle.csv`. Les sorties détaillées restent dans le dossier privé, sous `scelle/evaluation_v1.0.0/`. Ils sont publiés tels quels, même si un objectif n'est pas atteint. Relancer le contrôle ensuite : le journal d'ouverture doit apparaître et bloquer toute seconde évaluation.

## 5 Après l'ouverture

1. Supprimer l'archive en clair du poste d'exécution.
2. Commiter `test_scelle_resultats.json`, `catalogue_test_scelle.csv` et le journal d'ouverture.
3. Régénérer le rapport, qui ajoute seul la colonne du test scellé avec effectifs et intervalles : `python -m integration_recette.rapport_v1`.
4. Poser l'étiquette sur `main` :

```
git tag -a v1.0 -m "Axe 1 version 1.0"
git push origin v1.0
```

Aucun modèle n'est réglé à partir de ces résultats. Toute correction ultérieure se mesure sur un nouveau lot scellé, dont l'empreinte est publiée avant que les modèles ne le voient.

