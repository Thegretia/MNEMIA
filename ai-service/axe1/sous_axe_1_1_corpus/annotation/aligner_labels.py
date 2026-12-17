#!/usr/bin/env python3
"""Copie des labels YOLO en les renommant pour qu'ils portent le MÊME nom que l'image (exigé par YOLO,
LabelImg, CVAT et rapport_accord.py).

Cas du lot60b : images SYN-MEM-0001_SCAN_p001.jpg  /  labels SYN-MEM-0001_SCAN.txt
  python aligner_labels.py --images pages/ --labels labels/ --out labels_alignes/ --strip-suffix _p001
"""
import argparse
import shutil
from pathlib import Path

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("--images", required=True)
ap.add_argument("--labels", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--strip-suffix", default="_p001", help="suffixe de l'image absent du nom du label")
a = ap.parse_args()

out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
ok = manque = 0
for img in sorted(Path(a.images).iterdir()):
    if img.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        continue
    base = img.stem[:-len(a.strip_suffix)] if img.stem.endswith(a.strip_suffix) else img.stem
    src = Path(a.labels) / f"{base}.txt"
    if src.exists():
        shutil.copy2(src, out / f"{img.stem}.txt")
        ok += 1
    else:
        manque += 1
        print("label introuvable pour", img.name)
print(f"{ok} labels alignés dans {out} ; {manque} manquants")
