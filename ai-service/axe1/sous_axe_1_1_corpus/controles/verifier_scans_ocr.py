#!/usr/bin/env python3
"""MNEMIA - Jour 1 (1.1) - Rapport de préparation OCR (tâche MATOUKAM).

Vérifie que les scans synthétiques sont exploitables pour l'OCR et que leur
label est cohérent. Usage :
    python verifier_scans_ocr.py --corpus chemin/corpus --manifest documents.json \
        [--annotations annotations.json] [--out rapport_ocr]

Le manifeste est une liste (ou {"documents": [...]}) d'objets avec au moins :
doc_id, et si possible path/chemin, document_type/label, split, scanned/type.
Les noms de champs sont devinés ; adaptez FIELDS si besoin. Test scellé : les
documents du split "test" sont IGNORÉS (règle du projet).
"""
import argparse, csv, json, re, sys
from pathlib import Path
import cv2, numpy as np, pytesseract
from pdf2image import convert_from_path
from pypdf import PdfReader

FIELDS = {
    "id": ["doc_id", "id", "document_id"],
    "path": ["path", "chemin", "chemin_relatif", "file", "fichier"],
    "label": ["label", "document_type", "classe", "type_document"],
    "split": ["split"],
    "kind": ["scanned", "scan", "variant", "pdf_type", "type"],
}
KEYWORDS = ["memoire", "mémoire", "master", "encadr", "soutenu", "universit", "ecole", "école", "theme", "thème"]

def pick(d, key):
    for k in FIELDS[key]:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return None

def load_manifest(p):
    data = json.loads(Path(p).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = data.get("documents", list(data.values()))
    return data

def first_page(path):
    path = Path(path)
    if path.suffix.lower() == ".pdf":
        native = ""
        try:
            native = (PdfReader(str(path)).pages[0].extract_text() or "").strip()
        except Exception:
            pass
        img = convert_from_path(str(path), dpi=300, first_page=1, last_page=1)[0]
        return cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR), native
    return cv2.imread(str(path)), ""

def quality(gray):
    h, w = gray.shape
    sharp = cv2.Laplacian(gray, cv2.CV_64F).var()
    contrast = float(gray.std())
    _, b = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    ink = float((b > 0).mean())
    skew = 0.0
    pts = cv2.findNonZero(b)
    if pts is not None and len(pts) > 100:
        a = cv2.minAreaRect(pts)[-1]
        skew = a - 90 if a > 45 else a
        skew = float(-skew if abs(skew) < 45 else 0)
    return dict(w=w, h=h, sharp=round(sharp, 1), contrast=round(contrast, 1),
                ink=round(ink, 4), skew=round(skew, 2))

def preprocess(gray):
    g = cv2.fastNlMeansDenoising(gray, None, 10)
    return cv2.adaptiveThreshold(g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 15)

def ocr(img, lang):
    d = pytesseract.image_to_data(img, lang=lang, output_type=pytesseract.Output.DICT)
    words = [(t, float(c)) for t, c in zip(d["text"], d["conf"]) if t.strip() and float(c) >= 0]
    text = " ".join(t for t, _ in words)
    conf = round(sum(c for _, c in words) / len(words), 1) if words else 0.0
    return text, conf, len(words)

def verdict(q, conf, nwords):
    pb = []
    if min(q["w"], q["h"]) < 1000: pb.append("résolution faible")
    if q["sharp"] < 100: pb.append("flou")
    if q["contrast"] < 40: pb.append("contraste faible")
    if abs(q["skew"]) > 2: pb.append(f"inclinaison {q['skew']}°")
    if q["ink"] < 0.005: pb.append("page quasi vide")
    if nwords < 10: pb.append("très peu de texte lu")
    if conf < 60: pb.append(f"confiance OCR basse ({conf})")
    if conf >= 85 and nwords >= 10:   # OCR fiable : les alertes image restent informatives
        return "OUI", pb
    ok = "NON" if (nwords < 10 or conf < 50) else ("LIMITE" if pb else "OUI")
    return ok, pb

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corpus", required=True); ap.add_argument("--manifest", required=True)
    ap.add_argument("--annotations"); ap.add_argument("--out", default="rapport_ocr")
    ap.add_argument("--lang", default="fra+eng")
    a = ap.parse_args()
    langs = pytesseract.get_languages()
    lang = a.lang if all(l in langs for l in a.lang.split("+")) else "eng"
    if lang != a.lang: print(f"[!] Langue {a.lang} absente, repli sur {lang}", file=sys.stderr)
    ann = {}
    if a.annotations:
        raw = json.loads(Path(a.annotations).read_text(encoding="utf-8"))
        raw = raw.get("annotations", raw) if isinstance(raw, dict) else raw
        ann = {pick(x, "id"): x for x in raw} if isinstance(raw, list) else raw
    rows, skipped = [], 0
    for d in load_manifest(a.manifest):
        did, split = pick(d, "id"), str(pick(d, "split") or "")
        if split.lower() == "test":
            skipped += 1; continue
        rel = pick(d, "path"); p = Path(a.corpus) / rel if rel else None
        r = dict(doc_id=did, split=split, label=pick(d, "label"), path=rel, statut="", problemes="")
        if not p or not p.exists():
            r.update(statut="FICHIER MANQUANT"); rows.append(r); continue
        try:
            img, native = first_page(p)
            gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
            q = quality(gray)
            t_raw, c_raw, n_raw = ocr(gray, lang)
            t_pre, c_pre, n_pre = ocr(preprocess(gray), lang)
            text, conf, n = (t_pre, c_pre, n_pre) if c_pre > c_raw else (t_raw, c_raw, n_raw)
            ok, pb = verdict(q, conf, n)
            has_kw = any(k in text.lower() for k in KEYWORDS)
            lab = str(r["label"] or "").lower()
            coh = "" if not lab else ("OK" if (("memoire" in lab or "mémoire" in lab) == has_kw) else "A VERIFIER")
            r.update(q, texte_natif=bool(native), ocr_brut_conf=c_raw, ocr_prep_conf=c_pre,
                     mots=n, exploitable=ok, prepro_utile=c_pre > c_raw + 3,
                     coherence_label=coh, statut="OK", problemes="; ".join(pb),
                     zones_annotees=len(ann.get(did, {}).get("zones", ann.get(did, {}).get("boxes", []))) if ann else "")
        except Exception as e:
            r.update(statut=f"ERREUR: {e}")
        rows.append(r)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    cols = sorted({k for r in rows for k in r}, key=lambda k: list(rows[0]).index(k) if k in rows[0] else 99)
    with open(out / "scans_ocr.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader(); w.writerows(rows)
    tot = len(rows); c = lambda k, v: sum(1 for r in rows if r.get(k) == v)
    md = [f"# Rapport de préparation OCR - Jour 1 (MNEMIA 1.1)\n",
          f"- Documents examinés : {tot} (split test ignoré : {skipped})",
          f"- Exploitables : {c('exploitable','OUI')} | Limite : {c('exploitable','LIMITE')} | Non : {c('exploitable','NON')}",
          f"- Fichiers manquants / erreurs : {sum(1 for r in rows if r['statut']!='OK')}",
          f"- Labels à vérifier : {c('coherence_label','A VERIFIER')}",
          f"- Prétraitement utile sur : {sum(1 for r in rows if r.get('prepro_utile'))} pages",
          f"- Langue OCR : {lang}\n", "## Pages à traiter\n",
          "| doc_id | statut | problèmes |", "|---|---|---|"]
    md += [f"| {r['doc_id']} | {r.get('exploitable', r['statut'])} | {r['problemes']} |"
           for r in rows if r.get("exploitable") in ("LIMITE", "NON") or r["statut"] != "OK"]
    md += ["\n## Prétraitement recommandé\nBinarisation adaptative + débruitage ; redressement si inclinaison > 2° ; 300 dpi minimum.\n"]
    (out / "rapport_preparation_ocr.md").write_text("\n".join(md), encoding="utf-8")
    print("\n".join(md[:8])); print(f"\nFichiers : {out}/scans_ocr.csv, {out}/rapport_preparation_ocr.md")

if __name__ == "__main__":
    main()
