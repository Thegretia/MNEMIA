#!/usr/bin/env python3
"""Ajoute la colonne `split` à manifest.csv à partir des listes produites par generer_splits_mnemia.py.

Usage :
  python fusionner_splits.py manifest.csv artefacts_splits/ manifest_avec_split.csv [--colonne document_id] [--tolerer]

Lit train.txt, validation.txt, test.txt (un identifiant par ligne). Les identifiants de ces listes doivent être
EXACTEMENT ceux de la colonne document_id du manifest.csv (sinon ils sont signalés).
Contrôles : un identifiant dans deux listes = arrêt ; identifiant de liste absent du manifeste = signalé ;
ligne du manifeste sans split = signalée. Code de sortie 1 s'il reste des anomalies (sauf --tolerer).
Ne jamais versionner test.txt ni le fichier de sortie s'il contient des identifiants de test (voir .gitignore)."""
import csv
import sys
from pathlib import Path

args = [a for a in sys.argv[1:] if not a.startswith("--")]
tolerer = "--tolerer" in sys.argv
col = sys.argv[sys.argv.index("--colonne") + 1] if "--colonne" in sys.argv else "document_id"
if "--colonne" in sys.argv:
    args = [a for a in args if a != col]
if len(args) != 3:
    sys.exit(__doc__)
manifeste, dossier, sortie = args

split_de, doublons = {}, []
for nom, valeur in (("train.txt", "train"), ("validation.txt", "validation"), ("test.txt", "test")):
    f = Path(dossier) / nom
    if not f.exists():
        sys.exit(f"ARRET : {f} introuvable")
    for ligne in f.read_text(encoding="utf-8").splitlines():
        i = ligne.strip()
        if not i:
            continue
        if i in split_de and split_de[i] != valeur:
            doublons.append(i)
        split_de[i] = valeur
if doublons:
    sys.exit(f"ARRET : {len(doublons)} identifiant(s) présent(s) dans plusieurs listes (fuite), ex. {doublons[:3]}")

rows = list(csv.DictReader(open(manifeste, encoding="utf-8-sig")))
champs = list(rows[0].keys())
if col not in champs:
    sys.exit(f"ARRET : colonne {col} absente du manifeste ({champs})")
if "split" not in champs:
    champs.append("split")
ids_manifeste = {r[col] for r in rows}
sans_split = []
for r in rows:
    r["split"] = split_de.get(r[col], "")
    if not r["split"]:
        sans_split.append(r[col])
inconnus = sorted(set(split_de) - ids_manifeste)

with open(sortie, "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=champs)
    w.writeheader()
    w.writerows(rows)

from collections import Counter
print("Répartition :", dict(Counter(r["split"] or "(vide)" for r in rows)))
if inconnus:
    print(f"ATTENTION : {len(inconnus)} identifiant(s) des listes absent(s) du manifeste (IDs différents ?), ex. {inconnus[:3]}")
if sans_split:
    print(f"ATTENTION : {len(sans_split)} ligne(s) du manifeste sans split, ex. {sans_split[:3]}")
print("Écrit :", sortie)
sys.exit(1 if (inconnus or sans_split) and not tolerer else 0)
