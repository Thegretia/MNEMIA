"""Rend les pages des PDF en images PNG à 200 dpi, prêtes pour Label Studio et YOLO.

À lancer EN LOCAL : les mémoires réels sont des données nominatives (niveau N2).

    python pdf_to_pages.py --pdf-dir "C:/memoires/djonttu" --out pages_200dpi            # toutes les pages
    python pdf_to_pages.py --pdf-dir ... --out pages_200dpi --first-only                  # 1 PDF = 1 mémoire : page de garde seule
    python pdf_to_pages.py --pdf-dir ... --out pages_200dpi --pages 1,3                    # pages choisies (numérotées à partir de 1)

Nom des images : <nom_du_pdf>_p<numéro>.png (ex. S001_p001.png) ; ce nom sert de doc_id.
Écrit aussi <out>/inventaire.csv (doc_id, pdf, page, largeur, hauteur) et
<out>/label_studio_tasks.json à importer dans Label Studio (voir guide-annotation-zones.md).
"""
from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path

import pypdfium2 as pdfium

DPI = 200


def doc_prefix(pdf: Path) -> str:
    # « Copie de S001.pdf » -> « S001 » ; caractères sûrs uniquement
    name = re.sub(r"^(copie de|copy of)\s+", "", pdf.stem, flags=re.I)
    return re.sub(r"[^A-Za-z0-9_-]+", "_", name).strip("_")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--pdf-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--first-only", action="store_true", help="ne garder que la première page de chaque PDF")
    p.add_argument("--pages", help="liste de pages à garder, ex. 1,2")
    p.add_argument("--dpi", type=int, default=DPI)
    p.add_argument("--ls-url-prefix", default="/data/local-files/?d=",
                   help="préfixe d'URL Label Studio (stockage local) ; le chemin absolu de l'image est ajouté")
    a = p.parse_args()

    a.out.mkdir(parents=True, exist_ok=True)
    wanted = {int(x) for x in a.pages.split(",")} if a.pages else None
    rows, tasks = [], []
    for pdf_path in sorted(a.pdf_dir.glob("*.pdf")):
        pdf = pdfium.PdfDocument(str(pdf_path))
        prefix = doc_prefix(pdf_path)
        n = len(pdf)
        print(f"{pdf_path.name} : {n} pages")
        for i in range(n):
            num = i + 1
            if (a.first_only and num > 1) or (wanted and num not in wanted):
                continue
            doc_id = f"{prefix}_p{num:03d}"
            img = pdf[i].render(scale=a.dpi / 72).to_pil().convert("RGB")
            dst = a.out / f"{doc_id}.png"
            img.save(dst)
            rows.append({"doc_id": doc_id, "pdf": pdf_path.name, "page": num, "largeur": img.width, "hauteur": img.height})
            tasks.append({"data": {"image": a.ls_url_prefix + str(dst.resolve()).replace("\\", "/"), "doc_id": doc_id}})
        pdf.close()

    with open(a.out / "inventaire.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["doc_id", "pdf", "page", "largeur", "hauteur"])
        w.writeheader()
        w.writerows(rows)
    (a.out / "label_studio_tasks.json").write_text(json.dumps(tasks, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} images -> {a.out} (inventaire.csv, label_studio_tasks.json)")


if __name__ == "__main__":
    main()
