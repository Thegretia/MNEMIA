# Index d'entrée du classifieur

Responsable : HALIMATOU Sadiya · Code : `sous_axe_1_2_classification/construire_index.py` · Mise à jour : 18/12/2026

L'index relie chaque document du développement à son label, son pli, son image et son texte. Il est construit
depuis le corpus de la chaîne (identifiants `MNM-XXXXXX`) par le lecteur commun `commun/corpus.py`.

| | Valeur |
|---|---|
| Entrée | `documents.json`, `annotations.json`, `decoupage.json`, pages PNG, cache `textes_classification.json` (sous `MNEMIA_AXE1_DONNEES`) |
| Sortie | `resultats/1_2_classification/index_classifieur.csv` |
| Colonnes | `doc_id, label, type_pdf, pli, split, image, texte, texte_source, sha256_image` |
| Commande | `python -m sous_axe_1_2_classification.construire_index` (depuis `ai-service/axe1`) |
| Contrôles | identifiant au contrat, document du développement seulement, empreinte de la page 1 égale à celle du manifeste |
| Place dans la chaîne | outil de contrôle et d'échange : la chaîne lit les mêmes données par `donnees.charger_jeu` |

`texte` est le texte que lit la branche texte (natif ou OCR des deux premières pages). Si le cache n'est pas
encore construit, l'index prend le texte de vérité des quatre champs et l'écrit dans `texte_source` (`verite`).

Résultat du 18/12 sur le corpus synthétique : 490 documents (392 en entraînement, 98 en validation),
texte de la chaîne pour les 490.

Avant le 18/12, l'index portait sur les 6 couvertures d'exemple (`SYN-MEM-xxxx`) et un texte de vérité ;
cette version est remplacée.
