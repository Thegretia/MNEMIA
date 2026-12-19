# Référence de recette et contrôle avant ouverture du test scellé

Tâches J4 et J5 de DASSI Riostelle (19 et 20 décembre 2026). Outil : `integration_recette/reference_recette.py`. Tests : `tests/test_reference_recette.py` (10). Fichier produit : `resultats/recette/reference_recette.json`.

Rien ici n'ouvre l'archive scellée. L'ouverture reste réservée à `integration_recette/evaluer_test_scelle.py`, une seule fois, avec l'autorisation nominative du responsable technique (voir `plan_evaluation_scellee.md`).

## Référence figée (J4)

```bash
cd ai-service/axe1
python -m integration_recette.reference_recette preparer --version v0.5.0
```

Le fichier est construit uniquement à partir de fichiers versionnés et se reproduit à l'identique : empreinte publiée de `test_scelle_v1.tar`, composition attendue du test (82 documents et leurs quatre strates, lues dans `bilan_decoupage.json`), seuils des objectifs O1, O2, O3 et O5 lus dans `configs/axe1.yaml`, empreintes des poids de la version, SHA-256 des cinq fichiers de mesure de validation (O5, classification, fusion, détection, bout en bout) et liste des sorties attendues du pipeline. Un changement de l'un de ces fichiers après la préparation est signalé par le contrôle ci-dessous. Si une modification est légitime, la référence se régénère par un commit visible.

## Contrôle avant ouverture (J4 et J5)

```bash
python -m integration_recette.reference_recette controler --version v0.5.0 --sortie resultats/recette/controle_avant_ouverture.json
```

| Contrôle | Condition remplie |
|---|---|
| Référence figée | les fichiers versionnés sont ceux de la préparation |
| Archive scellée | l'archive du dossier de données existe et son SHA-256 égale l'empreinte publiée |
| Journal d'ouverture | aucun `journal_ouverture.json` |
| Promotion de la version | la version est active dans le registre et sa promotion porte le nom de la personne qui l'a validée |
| Poids de la version | chaque fichier présent a l'empreinte attendue (un fichier absent est un avertissement : les poids du GRU et de MobileNetV3 ne sont pas dans le dépôt) |
| Contrôle anti-fuite | le contrôle de la tâche J2 rend VALIDE |
| Date d'ouverture | au moins le 20 décembre 2026, fuseau Africa/Douala |

Verdicts : PRET (code 0), EN ATTENTE si seule la date manque, NON PRET sinon. Un verdict PRET indique que la commande d'ouverture sera acceptée ; il ne vaut pas autorisation.

## Procédure du 20 décembre

1. Lancer le contrôle ci-dessus et conserver sa sortie.
2. Le responsable technique et DASSI Riostelle constatent le verdict PRET et notent dans le journal de décisions la date, l'heure et le nom de la personne qui autorise.
3. Le responsable technique lance, une seule fois :

```bash
python -m integration_recette.evaluer_test_scelle --autorise-par "Nom du responsable technique" --version v0.5.0
```

4. `journal_ouverture.json` est écrit avant toute lecture ; les résultats arrivent dans `resultats/recette/test_scelle_resultats.json` et sont publiés tels quels, même si un objectif n'est pas atteint.
5. Relancer le contrôle : le journal d'ouverture doit alors apparaître et bloquer toute seconde évaluation.

## État au 18 décembre 2026

Référence régénérée le 18/12 (branche `axe1/1.1-dassi-reprise-j3-j5`) : les preuves de validation de la
classification ont été recalculées le jour même avec la variante image retenue. Contrôle du 18/12
(`resultats/recette/controle_avant_ouverture.json`) : **NON PRET**, comme attendu à cette date.

| Contrôle | Statut | Raison |
|---|---|---|
| Référence figée | ok | |
| Archive scellée | ko | l'archive locale est une régénération (`b05e72a4…`), pas l'archive d'origine (`055aa314…`) |
| Journal d'ouverture | ok | |
| Promotion de la version | ko | aucune promotion nominative de v0.5.0 dans le registre |
| Poids de la version | avertissement | poids hors dépôt, absents de l'environnement de contrôle |
| Contrôle anti-fuite | ok | VALIDE |
| Date d'ouverture | attente | avant le 20/12 |

Restent à faire avant le 20/12 : retrouver l'archive d'origine (ou resceller sur décision du responsable), puis
promouvoir nominativement la version évaluée.

## Points que le contrôle ne tranche pas

La promotion de v0.5.0 par une personne nommée n'est pas faite tant que le registre n'a pas d'entrée de promotion : le contrôle l'affiche en échec. L'archive régénérée sur une autre machine n'a pas l'empreinte publiée (voir `1_1_corpus/controle_anti_fuite.md`) : seule l'archive d'origine est évaluable.
