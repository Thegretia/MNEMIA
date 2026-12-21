#!/usr/bin/env python3
"""Jour 1 - NOU MEDEM Nerge : couvertures synthetiques normalisees + controle de coherence visuelle.

Entree : manifest/documents.json (liste de {doc_id, label, split, pdf_path}) et le dossier racine du corpus.
Sortie : covers/<doc_id>.png (taille fixe), rapport_coherence_couvertures.csv/.md

Usage :
  python normaliser_couvertures.py --root CORPUS/ --manifest CORPUS/manifest/documents.json --out sortie/
  python normaliser_couvertures.py --generate 12 --out demo/      # couvertures synthetiques de demonstration
"""
import argparse, csv, hashlib, json, random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H = 794, 1123  # A4 ~96 dpi

def render_first_page(pdf, zoom=2.0):
    import pymupdf as fitz
    with fitz.open(pdf) as d:
        pix = d[0].get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
        return Image.frombytes("RGB", (pix.width, pix.height), pix.samples)

def ahash(img, n=8):
    g = np.asarray(img.convert("L").resize((n, n)), dtype=np.float32)
    return "".join("1" if v else "0" for v in (g > g.mean()).flatten())

def generate(n, out):
    """Couvertures 100% synthetiques (aucune donnee reelle)."""
    out = Path(out); (out / "pdf_synth").mkdir(parents=True, exist_ok=True)
    random.seed(0); docs = []
    for i in range(n):
        label = "memoire" if i % 2 == 0 else "autre"
        im = Image.new("RGB", (W, H), "white"); d = ImageDraw.Draw(im)
        f = ImageFont.load_default()
        if label == "memoire":
            d.text((250, 80), "UNIVERSITE FICTIVE - MEMOIRE", fill="black", font=f)
            d.rectangle([100, 300, 700, 380], outline="black"); d.text((110, 330), f"THEME : Sujet synthetique {i}", fill="black", font=f)
            d.text((110, 500), f"Auteur : Nom{i} Prenom{i}", fill="black", font=f)
            d.text((110, 600), f"Encadrant : Dr Fictif{i}", fill="black", font=f)
            d.text((600, 1050), f"{2018 + i % 8}", fill="black", font=f)
        else:
            d.text((200, 200), f"FACTURE / DOCUMENT AUTRE #{i}", fill="black", font=f)
            for k in range(8): d.text((100, 300 + 40 * k), f"ligne {k} lorem ipsum", fill="black", font=f)
        doc_id = f"DOC{i:04d}"; p = out / "pdf_synth" / f"{doc_id}.pdf"
        im.save(p, "PDF", resolution=96)
        docs.append({"doc_id": doc_id, "label": label, "split": ["train", "train", "validation", "test"][i % 4], "pdf_path": f"pdf_synth/{doc_id}.pdf"})
    (out / "documents.json").write_text(json.dumps(docs, indent=2, ensure_ascii=False))
    return out / "documents.json", out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="."); ap.add_argument("--manifest")
    ap.add_argument("--out", default="sortie"); ap.add_argument("--generate", type=int, default=0)
    a = ap.parse_args()
    out = Path(a.out); root = Path(a.root)
    if a.generate:
        a.manifest, root = generate(a.generate, out); root = Path(root)
    docs = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    (out / "covers").mkdir(parents=True, exist_ok=True)
    rows, seen = [], {}
    for d in docs:
        r = {"doc_id": d["doc_id"], "label": d.get("label", ""), "split": d.get("split", ""), "statut": "ok", "anomalies": ""}
        an = []
        try:
            src = root / d["pdf_path"]
            img = render_first_page(src) if src.suffix.lower() == ".pdf" else Image.open(src).convert("RGB")
            ratio = img.width / img.height
            if abs(ratio - W / H) / (W / H) > 0.03: an.append(f"ratio_inhabituel={ratio:.3f}")
            if img.width > img.height: an.append("orientation_paysage")
            img = img.resize((W, H), Image.LANCZOS)
            g = np.asarray(img.convert("L"), dtype=np.float32)
            r["luminosite_moy"] = round(float(g.mean()), 1); r["contraste_std"] = round(float(g.std()), 1)
            if (g > 245).mean() > 0.995: an.append("page_quasi_vide")
            if g.std() < 15: an.append("contraste_faible")
            h = ahash(img)
            if h in seen: an.append(f"doublon_visuel_de={seen[h]}")
            else: seen[h] = d["doc_id"]
            p = out / "covers" / f"{d['doc_id']}.png"; img.save(p)
            r["sha256"] = hashlib.sha256(p.read_bytes()).hexdigest()
        except Exception as e:
            r["statut"] = "erreur"; an.append(str(e)[:80])
        r["anomalies"] = ";".join(an); rows.append(r)
    keys = ["doc_id", "label", "split", "statut", "luminosite_moy", "contraste_std", "sha256", "anomalies"]
    with open(out / "rapport_coherence_couvertures.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys, extrasaction="ignore"); w.writeheader(); w.writerows(rows)
    ok = sum(r["statut"] == "ok" for r in rows); an = [r for r in rows if r["anomalies"]]
    (out / "rapport_coherence_couvertures.md").write_text(
        f"# Couvertures synthetiques normalisees\n\n- Taille cible : {W}x{H} PNG RGB\n- Documents : {len(rows)} | OK : {ok} | erreurs : {len(rows)-ok}\n- Documents avec anomalies : {len(an)}\n\n"
        + "\n".join(f"- {r['doc_id']} : {r['anomalies']}" for r in an) + "\n", encoding="utf-8")
    print(f"{ok}/{len(rows)} couvertures normalisees -> {out/'covers'} ({len(an)} avec anomalies)")

if __name__ == "__main__":
    main()
