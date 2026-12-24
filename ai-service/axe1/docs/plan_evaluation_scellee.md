# Plan de l'évaluation scellée

## 1 Conditions d'ouverture

L'archive `test_scelle_v1.tar` (82 documents, dont 38 mémoires) est ouverte une seule fois, le 20 décembre 2026 ou après, conformément au plan collectif de l'axe 1. Le script `integration_recette/evaluer_test_scelle.py` refuse de s'exécuter si l'une des conditions suivantes manque :

1. la date du jour, dans le fuseau Africa/Douala, est au moins le 20 décembre 2026 (clé `decoupage.date_ouverture_test`) ;
2. le nom du responsable technique qui autorise l'ouverture est fourni (`--autorise-par`) ;
3. la version évaluée existe dans le registre avec le statut actif, donc figée et promue par une personne nommée ;
4. l'empreinte SHA-256 de l'archive est égale à celle publiée dans `sous_axe_1_1_corpus/scelle/test_scelle_v1.sha256` ;
5. aucun journal d'ouverture n'existe déjà.

Le journal d'ouverture est écrit avant toute lecture du contenu de l'archive. La file de vérification humaine n'est pas alimentée pendant cette évaluation, pour qu'aucun document du test ne rejoigne les données d'entraînement par la boucle contrôlée.

## 2 Écart de calendrier signalé

Le calendrier de sprint du responsable de l'axe place l'évaluation scellée le 18 décembre ; le plan collectif la place le 20 décembre. La configuration suit le plan collectif. Avancer la date demande de modifier `date_ouverture_test` par un commit visible avant l'ouverture.

## 3 Mesures et critères

| Objectif | Mesure | Critère de réussite | Incertitude publiée |
|---|---|---|---|
| O1 | rappel de la classe mémoire | au moins 0,85 | intervalle bootstrap à 95 % (2 000 tirages), effectif 38 mémoires |
| O2 | mAP à IoU 0,5 des quatre zones sur les couvertures de mémoire | au moins 0,40, ou repli justifié | AP par classe, effectif |
| O3 | part des champs exactement corrects (thème, auteurs, encadrants, année, résumé) | au moins 55 % | intervalle bootstrap par document |
| O5 | temps CPU par page sans GPU | moins de 30 s | moyenne, écart-type et maximum par page |

O5 est mesuré une première fois sur le pli de validation du développement (`integration_recette/mesure_temps_cpu.py`), puis relevé sur le test pendant l'évaluation scellée.

## 4 Commandes du 20 décembre

Procédure complète et état des conditions : [ouverture_test_scelle.md](ouverture_test_scelle.md).

Version évaluée depuis D18 : v1.0.0. Depuis un clone neuf, l'inscrire puis la faire promouvoir par une personne nommée (détail et contrôle préalable dans [reference_recette.md](reference_recette.md)) :

```bash
python -m integration_recette.boucle_controlee.gerer_registre inscrire-publiee --version v1.0.0
python -m integration_recette.boucle_controlee.gerer_registre promouvoir-initiale --version v1.0.0 --valide-par "Nom"
python -m integration_recette.boucle_controlee.gerer_registre lister
```

```bash
python -m integration_recette.evaluer_test_scelle --autorise-par "Nom du responsable technique" --version v1.0.0
```

Les résultats sont écrits dans `resultats/recette/`. Ils sont publiés tels quels, y compris si un objectif n'est pas atteint. Tout document ajouté après cette date rejoint le développement ou forme un second lot scellé avec sa propre empreinte publiée.
