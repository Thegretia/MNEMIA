# Découpage sans fuite et lot scellé des vrais mémoires

Tâche J1 du sous-axe 1.1 confiée à DASSI Riostelle : créer les splits, éviter les fuites, sceller le test, avec le fichier de chaque partie, l'archive du test et son SHA-256. Code : `sous_axe_1_1_corpus/decoupage_reel.py`, tests : `tests/test_decoupage_reel.py`. La procédure reprend celle de Riostelle (« MNEMIA — splits du corpus et test scellé », Drive du 17/12) en l'appliquant au protocole des vrais mémoires (`docs/protocole_donnees_reelles.md`).

Le corpus synthétique garde son propre découpage (`sous_axe_1_1_corpus/decoupage.py`, test scellé v1 publié dans `sous_axe_1_1_corpus/scelle/`). Ce document ne concerne que les vrais mémoires du Drive.

## Chaîne complète, du Drive au lot scellé
Depuis `ai-service/axe1`, avec `PRIVE` hors du dépôt (jamais commité) et `BRUT` le dossier du Drive téléchargé tel quel :

```
python -m sous_axe_1_1_corpus.manifeste.inventaire --entree $BRUT --sortie $PRIVE/manifest.csv --source-kind real --bilan $PRIVE/bilan_inventaire.json
python -m sous_axe_1_1_corpus.manifeste.verifier_manifeste --entree $BRUT --manifeste $PRIVE/manifest.csv
python -m sous_axe_1_1_corpus.manifeste.typologie --entree $BRUT --manifeste $PRIVE/manifest.csv --sortie $PRIVE --bilan $PRIVE/bilan_typologie.json
python -m sous_axe_1_1_corpus.decoupage_reel decouper --entree $BRUT --manifeste $PRIVE/manifest.csv --typologie $PRIVE/typologie.csv --sortie $PRIVE/splits --bilan $PRIVE/bilan_scellement.json
python -m sous_axe_1_1_corpus.decoupage_reel verifier --sortie $PRIVE/splits --typologie $PRIVE/typologie.csv
```

Les archives `.zip` du Drive sont à extraire dans `BRUT` avant l'inventaire (l'inventaire les signale `archive`) ; les fichiers Word sont à exporter en PDF (signalés `format_non_pdf`).

## Règles
1. Groupes : copies exactes (même `document_id`), quasi-copies relevées par la typologie, pièces d'un même mémoire déposées à part dans un même dossier (`ev_27_GRT_i1` et `ev_27_GRT_i2`, `D_015` et `D_015,5`). Des liens relevés à la main (couverture `page_unique` et son mémoire sous un autre nom) se donnent dans un CSV `document_id_a,document_id_b` passé par `--liens`.
2. Exclus, avec leur motif dans `splits.csv` : fichiers vides, corrompus, protégés, à convertir, à extraire.
3. Tirage de groupes entiers, stratifié par type (numérique, scanné, mixte, image) : 60 % « developpement », 40 % « scelle », graine 20261216 (`configs/axe1.yaml`, section `donnees_reelles`, protocole §3). Le nombre de groupes scellés est 40 % du total, réparti entre strates au plus fort reste. `--validation 0.2` découpe en plus le développement en « train » et « validation », par groupes entiers, si un réentraînement sur le réel est décidé.
4. Avant toute écriture, contrôle anti-fuite : un groupe, une copie exacte, une paire de quasi-copies ou les pièces d'un même mémoire ne peuvent pas être dans deux parties ; un document exclu n'est dans aucune. Au moindre écart, le script s'arrête sans rien écrire.
5. Scellement : archive `test_scelle_reel_v1.tar` déterministe (ordre trié, dates et propriétaires à zéro) ; ses membres s'appellent `<document_id>.pdf`, jamais le nom d'origine. Son SHA-256 est écrit à côté (`.sha256`) et dans le bilan, avec l'empreinte du lot calculée comme `donnees_reelles.inventaire.empreinte_lot`.
6. `verifier` relit `splits.csv`, refait les contrôles anti-fuite, recalcule le SHA-256 de l'archive et compare son contenu à la liste du lot scellé.

## Ce qui va sur GitHub et ce qui n'y va pas
- Jamais : le corpus, `manifest.csv`, `typologie.csv`, `anomalies.csv`, `splits.csv`, les listes `*.txt` d'identifiants, l'archive. Les listes du lot scellé restent privées pour que personne ne règle la chaîne en regardant le test.
- Possible, après accord du responsable de l'axe : `bilan_scellement.json` (effectifs, graine, SHA-256 de l'archive, empreinte du lot), à publier avant toute évaluation du lot scellé.
- L'archive n'est pas chiffrée : le scellement repose sur le stockage séparé, l'accès restreint et l'empreinte publiée.

## Contrôle sur l'échantillon réel (18/12)
Sur les 19 fichiers de l'échantillon (15 documents distincts) : 2 exclus (vide, Word), 13 répartis en 11 groupes, 7 en développement et 6 scellés ; la couverture `D_015,5` reste avec `D_015` et ses copies `ev_27_GRT_i1`/`i2` d'un autre dossier ; 0 erreur anti-fuite ; deux exécutions donnent la même archive à l'octet près. Ces chiffres valident l'outil, pas le partage définitif, qui se fait sur le corpus complet.
