#!/usr/bin/env python3
"""Jour 4 - NOU MEDEM Nerge : verification de la decoupe des zones + pretraitement image pour OCR cible.

Entrees : images de pages (covers/<doc_id>.png) + boites au format YOLO (labels/<doc_id>.txt : cls xc yc w h normalises,
          0=THEME 1=AUTEURS 2=ENCADRANTS 3=ANNEE) OU un predictions.json de detection
          ({doc_id: [{"classe": "THEME", "conf": 0.9, "bbox": [x1,y1,x2,y2] (pixels)}]}).
Sorties : crops/<doc_id>/<ZONE>.png (brut), ocr_ready/<doc_id>/<ZONE>.png (pretraite), rapport_crops.csv/.md

Pretraitement OCR : marge, mise a l'echelle (hauteur min 64 px), niveaux de gris, debruitage, binarisation Otsu.
Zones absentes : consignees, jamais inventees (le champ restera vide en aval).

Usage : python decouper_et_pretraiter_ocr.py --covers covers/ --labels labels/ --out sortie/
        python decouper_et_pretraiter_ocr.py --covers covers/ --predictions predictions.json --out sortie/
"""
import argparse, csv, json
from pathlib import Path
import cv2

ZONES = ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"]
MIN_H = 64; MARGE = 0.02; MIN_PX = 12

def boxes_from_yolo(txt, W, H):
    res = {}
    for ln in txt.read_text().splitlines():
        p = ln.split()
        if len(p) < 5: continue
        c, xc, yc, w, h = int(p[0]), *map(float, p[1:5])
        res[ZONES[c]] = ([(xc - w / 2) * W, (yc - h / 2) * H, (xc + w / 2) * W, (yc + h / 2) * H], 1.0)
    return res

def boxes_from_pred(lst):
    res = {}
    for b in lst:
        z = b["classe"]
        if z not in res or b.get("conf", 0) > res[z][1]: res[z] = (b["bbox"], b.get("conf", 0))
    return res

def preprocess(crop):
    h = crop.shape[0]
    if h < MIN_H:
        s = MIN_H / h; crop = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_CUBIC)
    g = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY); g = cv2.fastNlMeansDenoising(g, None, 7, 7, 21)
    _, b = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return cv2.copyMakeBorder(b, 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=255)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--covers", required=True); ap.add_argument("--labels"); ap.add_argument("--predictions"); ap.add_argument("--out", default="sortie")
    ap.add_argument("--manifest", help="documents.json : exclut le split test")
    a = ap.parse_args(); out = Path(a.out); rows = []
    skip = set()
    if a.manifest: skip = {d["doc_id"] for d in json.loads(Path(a.manifest).read_text(encoding="utf-8")) if d.get("split") == "test"}
    preds = json.loads(Path(a.predictions).read_text(encoding="utf-8")) if a.predictions else None
    for img_p in sorted(Path(a.covers).glob("*.png")):
        did = img_p.stem
        if did in skip: continue
        im = cv2.imread(str(img_p)); H, W = im.shape[:2]
        if preds is not None: boxes = boxes_from_pred(preds.get(did, []))
        else:
            lp = Path(a.labels) / f"{did}.txt"; boxes = boxes_from_yolo(lp, W, H) if lp.exists() else {}
        for z in ZONES:
            r = {"doc_id": did, "zone": z, "statut": "ok", "details": ""}
            if z not in boxes: r["statut"] = "absente"; rows.append(r); continue
            (x1, y1, x2, y2), conf = boxes[z]; det = []
            if x1 < 0 or y1 < 0 or x2 > W or y2 > H: det.append("debordement_corrige")
            mx, my = MARGE * W, MARGE * H / 2
            x1, y1, x2, y2 = max(0, int(x1 - mx)), max(0, int(y1 - my)), min(W, int(x2 + mx)), min(H, int(y2 + my))
            if x2 - x1 < MIN_PX or y2 - y1 < MIN_PX: r["statut"] = "trop_petite"; rows.append(r); continue
            crop = im[y1:y2, x1:x2]
            (out / "crops" / did).mkdir(parents=True, exist_ok=True); (out / "ocr_ready" / did).mkdir(parents=True, exist_ok=True)
            cv2.imwrite(str(out / "crops" / did / f"{z}.png"), crop); pre = preprocess(crop)
            cv2.imwrite(str(out / "ocr_ready" / did / f"{z}.png"), pre)
            ink = float((pre < 128).mean())
            if ink < 0.005: det.append("quasi_vide"); r["statut"] = "suspecte"
            if ink > 0.6: det.append("trop_noire"); r["statut"] = "suspecte"
            r.update(largeur=x2 - x1, hauteur=y2 - y1, conf=round(conf, 3), encre=round(ink, 4), details=";".join(det)); rows.append(r)
    keys = ["doc_id", "zone", "statut", "largeur", "hauteur", "conf", "encre", "details"]; out.mkdir(parents=True, exist_ok=True)
    with open(out / "rapport_crops.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    from collections import Counter
    c = Counter((r["zone"], r["statut"]) for r in rows)
    md = "# Crops de zones et pretraitement OCR\n\n- Marge : 2 %, hauteur min 64 px, niveaux de gris + debruitage + Otsu\n\n| Zone | ok | absente | trop_petite | suspecte |\n|---|---|---|---|---|\n"
    md += "\n".join(f"| {z} | " + " | ".join(str(c[(z, s)]) for s in ("ok", "absente", "trop_petite", "suspecte")) + " |" for z in ZONES)
    (out / "rapport_crops.md").write_text(md + "\n", encoding="utf-8"); print(md)

if __name__ == "__main__":
    main()
