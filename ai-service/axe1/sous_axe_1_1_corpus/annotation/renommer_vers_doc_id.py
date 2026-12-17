#!/usr/bin/env python3
"""Renomme des fichiers (labels YOLO ou images) de SYN-MEM-NNNN... vers l'identifiant officiel <document_id>_p1.
Utilise pages_index.csv (colonnes document_id, id_synthetique, image) produit par rendu_pages.py.

Usage :
  python renommer_vers_doc_id.py --index pages_index.csv --src labels/ --out labels_doc/ [--ext .txt]
Reconnaît SYN-MEM-0001.txt, SYN-MEM-0001_SCAN.txt, SYN-MEM-0001_SCAN_p001.txt ... -> DOC-xxxxxxxxxxxxxxxx_p1.txt
Les fichiers sans correspondance sont listés et non copiés (code de sortie 1)."""
import argparse, csv, re, shutil, sys
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--index", required=True)
ap.add_argument("--src", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--ext", default=None, help="n'agir que sur cette extension (ex. .txt)")
a = ap.parse_args()
cible = {r["id_synthetique"]: Path(r["image"]).stem for r in csv.DictReader(open(a.index, encoding="utf-8-sig"))}
out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
ok, sans = 0, []
for f in sorted(Path(a.src).iterdir()):
    if not f.is_file() or (a.ext and f.suffix.lower() != a.ext) or f.name.lower() == "classes.txt":
        continue
    m = re.search(r"SYN-MEM-\d{4}", f.name)
    if m and m.group(0) in cible:
        shutil.copy2(f, out / (cible[m.group(0)] + f.suffix)); ok += 1
    else:
        sans.append(f.name)
print(f"{ok} fichiers renommés dans {out} ; {len(sans)} sans correspondance")
for n in sans[:10]: print("  sans correspondance :", n)
sys.exit(1 if sans else 0)
