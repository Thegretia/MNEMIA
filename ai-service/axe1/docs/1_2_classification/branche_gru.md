# Branche texte GRU : tokenizer, séquences, entraînement, score_texte

Tâche J2 (17/12/2026) de KPOUMIE Amza, reprise le 18/12/2026. Code : `sous_axe_1_2_classification/modeles.py` (`Tokeniseur`, `ReseauGRU`, `ModeleGRU`) et `entrainer_gru.py` ; persistance avec contrôle d'empreinte : `persistance.py`. Tests : `tests/test_entrainer_gru.py` (3), `tests/test_robustesse_texte.py`, `tests/test_classification.py`.

## Chaîne

1. **Texte d'entrée** : deux premières pages. Couche texte pour les PDF numériques ; OCR Tesseract avec le prétraitement retenu en 1.4 (`fond`) pour les scans (`donnees.texte_document`).
2. **Nettoyage** : `modeles.normaliser_texte`. Règles de DONTSAGUE (NFC, ligatures, caractères invisibles), puis minuscules et ponctuation retirée ; accents et mots conservés.
3. **Tokenizer** : vocabulaire de mots appris sur l'entraînement seul. Mots vus au moins deux fois, 6 000 au plus ; 0 = remplissage, 1 = mot inconnu.
4. **Séquences** : 160 jetons, tronquées au-delà, complétées par des 0.
5. **Réseau** : plongement de dimension 64, GRU bidirectionnel à une couche (64 unités par sens), max-pooling masqué, couche linéaire, sigmoïde = P(mémoire).
6. **Entraînement** : AdamW (taux 0,003, décroissance 1e-4), 12 époques, lots de 32, graine 11 (`commun/graines.py`).

```bash
cd ai-service/axe1
export MNEMIA_AXE1_DONNEES=<racine des données>
python -m sous_axe_1_2_classification.entrainer_gru --version v0.6.0
```

## Résultat du 18/12 (`resultats/1_2_classification/gru_v0.6.0.json`)

| | Valeur |
|---|---|
| Entraînement | 392 documents (181 mémoires), 12,3 s sur 2 cœurs CPU |
| Validation (pli 0, jamais vu) | 98 documents (45 mémoires) |
| AUC, précision moyenne | 1,000 ; 1,000 |
| Au seuil 0,5 | rappel 1,000, précision 1,000 (45 VP, 0 FP, 0 FN, 53 VN) |
| Inférence | 0,73 ms par document |
| Vocabulaire | 708 mots (dont 2 réservés) |
| Longueur utile moyenne | 133 jetons ; 24 % des textes d'entraînement tronqués à 160 |
| Jetons inconnus | 2,5 % en entraînement, 3,4 % en validation |
| Rechargement | les poids relus redonnent exactement les mêmes scores ; deux exécutions donnent les mêmes empreintes |

Le score de chaque document de validation est dans `score_texte_validation_v0.6.0.json`, arrondi à 4 décimales comme le demande le cahier des charges.

## Poids et tokenizer

Règle du dépôt : aucun `.pt` n'est versionné. Les fichiers sont écrits dans `<données>/modeles/v0.6.0/classification/gru/`, et leurs empreintes sont publiées :

- `gru.pt` (1,7 Mo) : `de977557ed2338117e9555c9b588e2f66d955750c7693de1f18d9a63ec09aeaa`
- `gru_tokeniseur.json` : `8b0b036be0086c3c084db08a375927df42dc91eedead3c56dba88a53678bfce1`

`persistance.charger` refuse tout fichier dont l'empreinte diffère (test `test_fichier_modifie_refuse`).

## Limite

Le score parfait vient du corpus synthétique : chaque couverture de mémoire porte les mots « mémoire » ou « en vue de l'obtention ». Le GRU apprend surtout ces indices (voir la robustesse au texte tronqué dans `robustesse_texte.md`). Il faudra le réentraîner et le mesurer sur les vrais mémoires avant de lui faire confiance.
