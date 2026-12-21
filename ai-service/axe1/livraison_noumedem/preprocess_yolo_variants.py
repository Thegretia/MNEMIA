#!/usr/bin/env python3
"""Jour 3 - NOU MEDEM Nerge : variantes de pretraitement image pour YOLOv8n.

Principe : transformations PHOTOMETRIQUES uniquement (pas de recadrage/rotation/redimensionnement) afin que les
labels YOLO (coordonnees normalisees) restent valides sans modification. YOLO fait lui-meme son letterbox (imgsz).

Entree : dataset YOLO  <ds>/images/{train,val}/*.png  et  <ds>/labels/{train,val}/*.txt
Sortie : <out>/<variante>/{images,labels}/... + <variante>/data.yaml  (le split test n'est jamais traite)

Usage : python preprocess_yolo_variants.py --dataset yolo_ds/ --out variantes/
Puis  : yolo detect train data=variantes/clahe/data.yaml model=yolov8n.pt imgsz=640 epochs=50
"""
import argparse, shutil
from pathlib import Path
import cv2, numpy as np

CLASSES = ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"]

def v_baseline(im): return im
def v_gray(im): g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
def v_clahe(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY); g = cv2.createCLAHE(2.0, (8, 8)).apply(g); return cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
def v_denoise_sharpen(im):
    g = cv2.fastNlMeansDenoising(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), None, 10, 7, 21)
    bl = cv2.GaussianBlur(g, (0, 0), 1.5); s = cv2.addWeighted(g, 1.6, bl, -0.6, 0); return cv2.cvtColor(s, cv2.COLOR_GRAY2BGR)
def v_binarize(im):
    g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    b = cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15); return cv2.cvtColor(b, cv2.COLOR_GRAY2BGR)

VARIANTS = {"baseline": v_baseline, "gray": v_gray, "clahe": v_clahe, "denoise_sharpen": v_denoise_sharpen, "binarize": v_binarize}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True); ap.add_argument("--out", default="variantes")
    ap.add_argument("--variants", nargs="*", default=list(VARIANTS)); a = ap.parse_args()
    ds, out = Path(a.dataset), Path(a.out); log = []
    for v in a.variants:
        fn = VARIANTS[v]; n = 0
        for split in ("train", "val"):
            idir = ds / "images" / split
            if not idir.exists(): continue
            (out / v / "images" / split).mkdir(parents=True, exist_ok=True); (out / v / "labels" / split).mkdir(parents=True, exist_ok=True)
            for p in sorted(idir.glob("*")):
                im = cv2.imread(str(p))
                if im is None: log.append(f"illisible: {p}"); continue
                cv2.imwrite(str(out / v / "images" / split / (p.stem + ".png")), fn(im))
                lab = ds / "labels" / split / (p.stem + ".txt")
                if lab.exists(): shutil.copy(lab, out / v / "labels" / split / lab.name)
                else: log.append(f"label manquant: {p.name}")
                n += 1
        names = "\n".join(f"  {i}: {c}" for i, c in enumerate(CLASSES))
        (out / v / "data.yaml").write_text(f"path: {(out / v).resolve()}\ntrain: images/train\nval: images/val\nnames:\n{names}\n")
        print(f"{v}: {n} images")
    (out / "journal_pretraitement.txt").write_text("\n".join(log) or "aucune anomalie", encoding="utf-8")

if __name__ == "__main__":
    main()
