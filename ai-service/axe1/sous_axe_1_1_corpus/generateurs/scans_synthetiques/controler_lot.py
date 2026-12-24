"""Contrôle qualité d'un lot de pages de garde synthétiques (format lot60 : images/, labels/, fields/, index.csv).

    python sous_axe_1_1_corpus/generateurs/scans_synthetiques/controler_lot.py --lot lot60b [--lot-precedent lot60] --out rapport_qualite_lot60b.md
Contrôles : fichiers présents pour chaque doc_id ; source_kind=synthetic ; dimensions ; une boîte YOLO max par classe,
dans l'image ; cohérence entre YOLO et fields (IoU) ; règles du guide d'annotation (libellé « Thème : » ou « Année académique »
inclus dans la boîte, année au format AAAA-AAAA) ; doc_id réutilisés avec un contenu différent d'un lot précédent ;
doc_id au format de la chaîne (MNM-XXXXXX).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter
from pathlib import Path

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from commun.corpus import MOTIF_DOC_ID

CLASSES = ["titre", "auteurs", "encadrants", "annee"]
CHAMPS = {"THEME": 0, "TITRE": 0, "AUTEURS": 1, "ENCADRANTS": 2, "ANNEE": 3}


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def iou(a, b):
    ix = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    i = ix * iy
    u = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - i
    return i / u if u else 0.0


def controler(lot: Path, precedent: Path | None):
    with open(lot / "index.csv", encoding="utf-8-sig", newline="") as f:
        index = list(csv.DictReader(f))
    lignes, compte = [], Counter()
    for r in index:
        d, pb, avert = r["doc_id"], [], []
        img, lab, fld = lot / r["image"], lot / r["yolo"], lot / r["fields"]
        for p in (img, lab, fld):
            if not p.exists():
                pb.append(f"fichier manquant : {p.relative_to(lot)}")
        if r.get("source_kind") != "synthetic":
            pb.append(f"source_kind={r.get('source_kind')!r} (N0 exige synthetic)")
        if not MOTIF_DOC_ID.match(d or ""):
            pb.append(f"identifiant hors contrat : {d!r} (attendu MNM-XXXXXX)")
        if pb:
            lignes.append({"doc_id": d, "erreurs": pb, "avertissements": avert}); continue
        W, H = Image.open(img).size
        yolo = {}
        for l in lab.read_text(encoding="utf-8").split("\n"):
            v = l.split()
            if len(v) != 5:
                continue
            c, cx, cy, w, h = int(v[0]), *map(float, v[1:])
            if c in yolo:
                pb.append(f"plusieurs boîtes pour la classe {CLASSES[c]}")
            if not (0 <= cx - w / 2 and cx + w / 2 <= 1.0005 and 0 <= cy - h / 2 and cy + h / 2 <= 1.0005):
                pb.append(f"boîte {CLASSES[c]} hors image")
            yolo[c] = [(cx - w / 2) * W, (cy - h / 2) * H, (cx + w / 2) * W, (cy + h / 2) * H]
        fj = json.loads(fld.read_text(encoding="utf-8"))
        if (fj.get("width"), fj.get("height")) != (W, H):
            pb.append(f"dimensions fields {fj.get('width')}x{fj.get('height')} ≠ image {W}x{H}")
        for nom, z in (fj.get("fields") or {}).items():
            c = CHAMPS.get(nom.upper())
            if c is None or "box_px" not in z:
                continue
            if c not in yolo:
                pb.append(f"{nom} dans fields mais absent des labels YOLO")
            elif iou(yolo[c], z["box_px"]) < 0.9:
                pb.append(f"{nom} : YOLO et fields divergent (IoU {iou(yolo[c], z['box_px']):.2f})")
            txt = z.get("text")
            if nom.upper() == "ANNEE" and isinstance(txt, str):
                if re.search(r"ann[ée]e", txt, re.I):
                    avert.append("annee : la boîte inclut le libellé « Année académique » (guide : chiffres seuls)")
                    compte["annee_avec_libelle"] += 1
                if not re.search(r"(19|20)\d\d\s*[-/]\s*(19|20)\d\d", txt):
                    avert.append(f"annee : format inattendu {txt!r}")
                if "/" in txt:
                    compte["annee_avec_slash"] += 1
            if nom.upper() in ("THEME", "TITRE") and r.get("style") == "enspd":
                avert.append("titre : style enspd, « THÈME : » est sur la même ligne et donc dans la boîte (guide : exclu)")
                compte["titre_avec_libelle"] += 1
        manquantes = [CLASSES[c] for c in range(4) if c not in yolo]
        if manquantes:
            compte["classes_absentes"] += 1
            avert.append(f"classes absentes : {manquantes}")
        lignes.append({"doc_id": d, "style": r.get("style", ""), "erreurs": pb, "avertissements": avert})
    collisions = []
    if precedent:
        for r in index:
            p_old = precedent / r["image"]
            if p_old.exists() and sha(p_old) != sha(lot / r["image"]):
                collisions.append(r["doc_id"])
    return {"lot": lot.name, "nb_documents": len(index), "nb_erreurs": sum(bool(l["erreurs"]) for l in lignes),
            "compteurs": dict(compte), "styles": dict(Counter(r.get("style", "?") for r in index)),
            "doc_id_reutilises_contenu_different": collisions, "documents": lignes}


def en_markdown(r: dict, precedent: str | None) -> str:
    c = r["compteurs"]
    md = [f"# Contrôle qualité du lot {r['lot']}", "",
          f"- Documents : {r['nb_documents']} ; styles : {r['styles']}",
          f"- Documents avec erreur bloquante : **{r['nb_erreurs']}**",
          f"- Boîte `annee` incluant le libellé « Année académique » : {c.get('annee_avec_libelle', 0)}",
          f"- Année écrite avec « / » (ex. 2024/2025) : {c.get('annee_avec_slash', 0)}",
          f"- Boîte `titre` incluant « THÈME : » (style enspd) : {c.get('titre_avec_libelle', 0)}",
          f"- Pages avec au moins une classe absente : {c.get('classes_absentes', 0)}"]
    if precedent:
        n = len(r["doc_id_reutilises_contenu_different"])
        md.append(f"- doc_id identiques à {precedent} mais contenu différent : **{n}**"
                  + (" : identifiants non stables entre versions : générer la nouvelle version dans un autre lot (--lot, plage MNM-2LLNNN, voir commun/corpus.py) ou figer v1." if n else ""))
    err = [d for d in r["documents"] if d["erreurs"]]
    if err:
        md += ["", "## Erreurs bloquantes", ""] + [f"- {d['doc_id']} : " + " ; ".join(d["erreurs"]) for d in err]
    return "\n".join(md) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lot", type=Path, required=True)
    ap.add_argument("--lot-precedent", type=Path)
    ap.add_argument("--out", type=Path, required=True, help="rapport .md (un .json est écrit à côté)")
    a = ap.parse_args(argv)
    r = controler(a.lot, a.lot_precedent)
    a.out.write_text(en_markdown(r, a.lot_precedent.name if a.lot_precedent else None), encoding="utf-8")
    a.out.with_suffix(".json").write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(a.out.read_text(encoding="utf-8"))
    return 0 if r["nb_erreurs"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
