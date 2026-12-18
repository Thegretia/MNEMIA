"""Transforme des PDF numériques synthétiques (N0) en PDF « image » qui simulent un scan,
et garde la trace de chaque scan vers son doc_id source.

Chaîne par page : rendu à 200 dpi -> teinte papier -> rotation légère + décalage -> flou
-> bruit -> compression JPEG -> ré-emballage en PDF sans couche texte.
Les paramètres sont tirés d'un générateur seedé par (seed, doc_id) : le même lot se régénère à l'identique.

    python sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py \
        --sources data/synthetique/pdf --out data/synthetique/scans \
        [--annotations data/synthetique/annotations_sources.json] [--seed 2026]

Produit dans <out> :
  pdf/<scan_id>.pdf               PDF image (un scan simulé par doc_id source)
  pages/<scan_id>_p001.jpg        page de garde scannée, 200 dpi (pour 1.3 détection et 1.4 OCR)
  scans_manifest.json             doc_id source, scan_id, empreintes SHA-256, paramètres de dégradation
  annotations_scans.json          (si --annotations) boîtes recalculées après rotation/décalage
Garde-fou N0 : une source dont la couche texte ne contient pas « SYNTHÉTIQUE » est refusée,
sauf --sans-controle-n0 (à n'utiliser que pour des PDF synthétiques d'une autre source).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import math
import random
import sys
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pymupdf as fitz  # PyMuPDF (AGPL-3.0)
from PIL import Image, ImageFilter

VERSION = "1.0"
SUFFIXE_SCAN = "_SCAN"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def sans_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").upper()


def est_synthetique(doc: fitz.Document) -> bool:
    meta = " ".join(str(v) for v in (doc.metadata or {}).values())
    texte = meta + " " + " ".join(p.get_text() for p in doc)
    return "SYNTHETIQUE" in sans_accents(texte)


NIVEAUX = {  # facteur appliqué aux plages de dégradation
    "leger": 0.5, "moyen": 1.0, "fort": 1.6,
}


def tirer_parametres(seed: int, doc_id: str) -> dict:
    """Paramètres de dégradation reproductibles pour un doc_id.

    Un niveau (léger / moyen / fort, tiré 40 / 40 / 20 %) module toutes les plages, pour que le lot
    couvre des scans propres comme des scans difficiles (utile pour mesurer la robustesse OCR et détection).
    """
    rng = random.Random(f"{seed}:{doc_id}")
    niveau = rng.choices(list(NIVEAUX), weights=[40, 40, 20])[0]
    k = NIVEAUX[niveau]
    return {
        "niveau": niveau,
        "angle_deg": round(rng.uniform(-1.5, 1.5) * k, 3),
        "decalage_px": [round(rng.randint(-15, 15) * k), round(rng.randint(-15, 15) * k)],
        "teinte_rgb": [rng.randint(236, 252), rng.randint(230, 246), rng.randint(212, 232)],
        "contraste": round(1 - rng.uniform(0.0, 0.15) * k, 3),          # encre délavée
        "eclairage": [round(rng.uniform(0.0, 0.10) * k, 3), rng.randint(0, 359)],  # gradient (force, direction °)
        "flou_rayon": round(rng.uniform(0.3, 1.0) * k, 2),
        "bruit_sigma": round(rng.uniform(3.0, 8.0) * k, 2),
        "poussiere": round(rng.uniform(0.0, 0.0006) * k, 5),            # densité de points noirs/blancs
        "pliure_y": round(rng.uniform(0.3, 0.7), 3) if rng.random() < 0.25 * k else None,
        "perforations": rng.random() < 0.2 * k,
        "ombre_bord": rng.choice(["aucune", "gauche", "droite"]),
        "jpeg_qualite": max(35, round(rng.randint(60, 85) - (k - 1) * 20)),
        "graine_bruit": rng.randint(0, 2**31 - 1),
    }


def matrice_affine(w: int, h: int, angle_deg: float, dx: int, dy: int):
    """Transformation appliquée aux points de la page (rotation autour du centre puis décalage).

    Renvoie une fonction (x, y) -> (x', y') dans le repère de l'image scannée.
    PIL tourne dans le sens antihoraire pour un angle positif (axe y vers le bas).
    """
    a = math.radians(angle_deg)
    cx, cy = w / 2, h / 2
    ca, sa = math.cos(a), math.sin(a)

    def f(x, y):
        X, Y = x - cx, y - cy
        return cx + X * ca + Y * sa + dx, cy - X * sa + Y * ca + dy
    return f


def transformer_bbox(bbox, f, w, h):
    x, y, bw, bh = bbox
    pts = [f(x, y), f(x + bw, y), f(x, y + bh), f(x + bw, y + bh)]
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    x0, y0 = max(0, min(xs)), max(0, min(ys))
    x1, y1 = min(w, max(xs)), min(h, max(ys))
    return [round(x0), round(y0), round(x1 - x0), round(y1 - y0)]


def degrader(img: Image.Image, p: dict) -> Image.Image:
    """Applique la chaîne de dégradation. Seules la rotation et le décalage déplacent le contenu :
    les boîtes se recalculent donc exactement avec matrice_affine()."""
    teinte = tuple(p["teinte_rgb"])
    rng = np.random.default_rng(p["graine_bruit"])
    a = np.asarray(img.convert("RGB"), dtype=np.float32)
    h, w = a.shape[:2]
    # 1. encre délavée (contraste réduit vers le blanc) puis teinte papier
    c = p.get("contraste", 1.0)
    a = 255 - (255 - a) * c
    a = a * (np.array(teinte, dtype=np.float32) / 255)
    img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    # 2. rotation légère + décalage (feuille mal posée sur la vitre)
    img = img.rotate(p["angle_deg"], resample=Image.BICUBIC, expand=False, fillcolor=teinte,
                     translate=tuple(p["decalage_px"]))
    # 3. flou optique
    img = img.filter(ImageFilter.GaussianBlur(p["flou_rayon"]))
    a = np.asarray(img, dtype=np.float32)
    # 4. éclairage non uniforme (gradient linéaire)
    force, direction = p.get("eclairage", [0.0, 0])
    if force:
        t = math.radians(direction)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        g = ((xx / w - 0.5) * math.cos(t) + (yy / h - 0.5) * math.sin(t))
        a *= (1 - force * (g + 0.5))[..., None]
    # 5. pliure : ligne sombre horizontale estompée
    if p.get("pliure_y"):
        y0 = int(p["pliure_y"] * h)
        prof = np.exp(-((np.arange(h) - y0) / 6.0) ** 2) * 40
        a -= prof[:, None, None]
    # 6. ombre de reliure sur un bord
    if p["ombre_bord"] != "aucune":
        larg = max(1, w // 25)
        rampe = np.linspace(70, 0, larg, dtype=np.float32)
        if p["ombre_bord"] == "gauche":
            a[:, :larg] -= rampe[None, :, None]
        else:
            a[:, w - larg:] -= rampe[::-1][None, :, None]
    # 7. trous de perforation dans la marge gauche
    if p.get("perforations"):
        r = max(6, w // 80)
        yy, xx = np.ogrid[0:h, 0:w]
        for fy in (0.35, 0.65):
            a[(xx - w * 0.04) ** 2 + (yy - h * fy) ** 2 <= r * r] = 30
    # 8. bruit capteur + poussière
    a += rng.normal(0, p["bruit_sigma"], size=(h, w))[..., None]
    d = p.get("poussiere", 0)
    if d:
        m = rng.random((h, w))
        a[m < d / 2] = 20
        a[(m >= d / 2) & (m < d)] = 250
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


EXT_IMAGES = (".png", ".jpg", ".jpeg", ".tif", ".tiff")


def pages_source(src: Path, dpi: int):
    """Renvoie [(image PIL, largeur_pt, hauteur_pt)] : rendu des pages d'un PDF, ou l'image telle quelle."""
    if src.suffix.lower() in EXT_IMAGES:
        img = Image.open(src).convert("RGB")
        return [(img, img.width * 72 / dpi, img.height * 72 / dpi)]
    out = []
    with fitz.open(src) as doc:
        for page in doc:
            pix = page.get_pixmap(dpi=dpi, alpha=False)
            out.append((Image.frombytes("RGB", (pix.width, pix.height), pix.samples), page.rect.width, page.rect.height))
    return out


def lire_index(path: Path | None) -> dict:
    """index.csv du lot 1.1 (doc_id, source_kind, label, image, yolo, fields) -> {doc_id: ligne}."""
    if not path:
        return {}
    import csv
    with open(path, encoding="utf-8-sig", newline="") as f:
        return {r["doc_id"]: r for r in csv.DictReader(f)}


def controle_n0_ok(src: Path, doc_id: str, index: dict) -> bool:
    """N0 : ligne d'index source_kind=synthetic, ou (PDF) mention « SYNTHÉTIQUE » dans le texte."""
    if doc_id in index:
        return index[doc_id].get("source_kind", "").strip().lower() == "synthetic"
    if src.suffix.lower() == ".pdf":
        with fitz.open(src) as d:
            return est_synthetique(d)
    return False


def simuler(src: Path, doc_id: str, out: Path, dpi: int, p: dict, controle_n0: bool, index: dict | None = None) -> dict:
    scan_id = doc_id + SUFFIXE_SCAN
    if controle_n0 and not controle_n0_ok(src, doc_id, index or {}):
        raise ValueError(f"{src.name} : non reconnu comme synthétique (index source_kind != synthetic "
                         "ou mention « SYNTHÉTIQUE » absente), source refusée (règle N0)")
    scan = fitz.open()
    pages_info = []
    for i, (img, wpt, hpt) in enumerate(pages_source(src, dpi), start=1):
        img = degrader(img, p)
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=p["jpeg_qualite"])
        if i == 1:
            (out / "pages").mkdir(parents=True, exist_ok=True)
            (out / "pages" / f"{scan_id}_p001.jpg").write_bytes(buf.getvalue())
        np_ = scan.new_page(width=wpt, height=hpt)
        np_.insert_image(np_.rect, stream=buf.getvalue())
        pages_info.append({"page": i, "largeur_px": img.width, "hauteur_px": img.height})
    scan.set_metadata({
        "title": scan_id,
        "subject": "Scan simulé - corpus synthétique N0 (MNEMIA axe 1)",
        "keywords": f"doc_id={doc_id};scan_id={scan_id};synthetique=1",
        "creator": f"simuler_scans.py v{VERSION}",
        "producer": "PyMuPDF",
    })
    dest = out / "pdf" / f"{scan_id}.pdf"
    dest.parent.mkdir(parents=True, exist_ok=True)
    scan.save(dest, garbage=3, deflate=True)
    return {
        "scan_id": scan_id,
        "doc_id": doc_id,
        "type_pdf": "scan_simule",
        "synthetique": True,
        "niveau": "N0",
        "source_fichier": src.name,
        "source_sha256": sha256(src),
        "scan_pdf": f"pdf/{scan_id}.pdf",
        "scan_sha256": sha256(dest),
        "page_garde_jpg": f"pages/{scan_id}_p001.jpg",
        "page_garde_sha256": sha256(out / "pages" / f"{scan_id}_p001.jpg"),
        "nb_pages": len(pages_info),
        "dpi": dpi,
        "pages": pages_info,
        "degradations": p,
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", type=Path, required=True,
                    help="dossier des sources <doc_id>.pdf ou <doc_id>.png (pages de garde rendues à 200 dpi)")
    ap.add_argument("--index", type=Path, help="index.csv du lot 1.1 (contrôle N0 par source_kind=synthetic)")
    ap.add_argument("--fields", type=Path, help="dossier fields/<doc_id>.json (box_px [x0,y0,x1,y1]) à recalculer")
    ap.add_argument("--labels-yolo", type=Path, help="dossier <doc_id>.txt au format YOLO, à recalculer pour les scans")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--annotations", type=Path, help="annotations.json des sources (boîtes à 200 dpi)")
    ap.add_argument("--seed", type=int, default=2026)
    ap.add_argument("--lot", default="", help="nom/version du lot source (ex. lot60b), écrit au manifeste")
    ap.add_argument("--dpi", type=int, default=200)
    ap.add_argument("--sans-controle-n0", action="store_true")
    a = ap.parse_args(argv)

    sources = sorted(p for p in a.sources.iterdir() if p.suffix.lower() in (".pdf",) + EXT_IMAGES)
    index = lire_index(a.index)
    if not sources:
        print(f"Aucun PDF dans {a.sources}", file=sys.stderr)
        return 1
    a.out.mkdir(parents=True, exist_ok=True)
    entrees, erreurs = [], []
    for src in sources:
        doc_id = src.stem
        try:
            entrees.append(simuler(src, doc_id, a.out, a.dpi, tirer_parametres(a.seed, doc_id),
                                   not a.sans_controle_n0, index))
            print(f"ok  {doc_id} -> {doc_id}{SUFFIXE_SCAN}")
        except Exception as e:  # un document refusé n'arrête pas le lot
            erreurs.append({"doc_id": doc_id, "erreur": str(e)})
            print(f"ERR {doc_id} : {e}", file=sys.stderr)

    manifeste = {
        "version": VERSION,
        "genere_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "synthetique": True,
        "niveau": "N0",
        "seed": a.seed,
        "lot_source": a.lot,
        "repartition_niveaux": {n: sum(e["degradations"]["niveau"] == n for e in entrees) for n in NIVEAUX},
        "dpi": a.dpi,
        "outil": "sous_axe_1_1_corpus/generateurs/scans_synthetiques/simuler_scans.py",
        "nb_scans": len(entrees),
        "scans": entrees,
        "refuses": erreurs,
    }
    with open(a.out / "scans_manifest.json", "w", encoding="utf-8") as f:
        json.dump(manifeste, f, ensure_ascii=False, indent=2)

    if a.annotations:
        ann = json.loads(a.annotations.read_text(encoding="utf-8"))
        if isinstance(ann, dict):
            ann = ann.get("documents") or ann.get("annotations") or []
        par_id = {d["doc_id"]: d for d in ann}
        sortie = []
        for e in entrees:
            d = par_id.get(e["doc_id"])
            if d is None:
                continue
            w, h = e["pages"][0]["largeur_px"], e["pages"][0]["hauteur_px"]
            p = e["degradations"]
            f = matrice_affine(w, h, p["angle_deg"], *p["decalage_px"])
            sortie.append({"doc_id": e["scan_id"], "doc_id_source": e["doc_id"], "largeur": w, "hauteur": h,
                           "boites": [{"label": b["label"], "bbox": transformer_bbox(b["bbox"], f, w, h)}
                                      for b in d.get("boites", [])]})
        with open(a.out / "annotations_scans.json", "w", encoding="utf-8") as fo:
            json.dump(sortie, fo, ensure_ascii=False, indent=2)

    if a.labels_yolo:
        (a.out / "labels").mkdir(parents=True, exist_ok=True)
        for e in entrees:
            lab = a.labels_yolo / f"{e['doc_id']}.txt"
            if not lab.exists():
                continue
            w, h = e["pages"][0]["largeur_px"], e["pages"][0]["hauteur_px"]
            p = e["degradations"]
            f = matrice_affine(w, h, p["angle_deg"], *p["decalage_px"])
            lignes = []
            for l in lab.read_text(encoding="utf-8").split("\n"):
                v = l.split()
                if len(v) != 5:
                    continue
                c, cx, cy, bw, bh = int(v[0]), *map(float, v[1:])
                x, y, ww, hh = transformer_bbox([(cx - bw / 2) * w, (cy - bh / 2) * h, bw * w, bh * h], f, w, h)
                lignes.append(f"{c} {(x + ww / 2) / w:.6f} {(y + hh / 2) / h:.6f} {ww / w:.6f} {hh / h:.6f}")
            (a.out / "labels" / f"{e['scan_id']}.txt").write_text("\n".join(lignes) + "\n", encoding="utf-8")
            e["labels_yolo"] = f"labels/{e['scan_id']}.txt"
        with open(a.out / "scans_manifest.json", "w", encoding="utf-8") as fo:
            json.dump(manifeste, fo, ensure_ascii=False, indent=2)

    if a.fields:
        (a.out / "fields").mkdir(parents=True, exist_ok=True)
        classes = {"THEME": "titre", "TITRE": "titre", "AUTEURS": "auteurs", "ENCADRANTS": "encadrants", "ANNEE": "annee"}
        contrat = []
        for e in entrees:
            fj = a.fields / f"{e['doc_id']}.json"
            if not fj.exists():
                continue
            d = json.loads(fj.read_text(encoding="utf-8"))
            w, h = e["pages"][0]["largeur_px"], e["pages"][0]["hauteur_px"]
            p = e["degradations"]
            f = matrice_affine(w, h, p["angle_deg"], *p["decalage_px"])
            boites = []
            for nom, z in (d.get("fields") or {}).items():
                if "box_px" in z:
                    x0, y0, x1, y1 = z["box_px"]
                    bb = transformer_bbox([x0, y0, x1 - x0, y1 - y0], f, w, h)
                    z["box_px"] = [bb[0], bb[1], bb[0] + bb[2], bb[1] + bb[3]]
                    if nom.upper() in classes:
                        boites.append({"label": classes[nom.upper()], "bbox": bb})
            d.update({"doc_id": e["scan_id"], "doc_id_source": e["doc_id"], "type_pdf": "scan_simule",
                      "width": w, "height": h})
            (a.out / "fields" / f"{e['scan_id']}.json").write_text(json.dumps(d, ensure_ascii=False, indent=2),
                                                                   encoding="utf-8")
            e["fields"] = f"fields/{e['scan_id']}.json"
            contrat.append({"doc_id": e["scan_id"], "doc_id_source": e["doc_id"], "largeur": w, "hauteur": h,
                            "boites": boites})
        with open(a.out / "annotations_scans.json", "w", encoding="utf-8") as fo:
            json.dump(contrat, fo, ensure_ascii=False, indent=2)
        with open(a.out / "scans_manifest.json", "w", encoding="utf-8") as fo:
            json.dump(manifeste, fo, ensure_ascii=False, indent=2)

    print(f"{len(entrees)} scans simulés, {len(erreurs)} refusés -> {a.out / 'scans_manifest.json'}")
    return 0 if not erreurs else 2


if __name__ == "__main__":
    sys.exit(main())
