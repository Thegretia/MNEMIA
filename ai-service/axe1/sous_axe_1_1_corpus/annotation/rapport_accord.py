#!/usr/bin/env python3
"""Mesure l'accord entre deux jeux d'annotations YOLO et le taux de corrections (Jours 3 à 5).

Usage :
  python rapport_accord.py --ref labels_annotateur/ --other labels_controleur/ \
         --classes classes.yaml --registre registre_lots.csv --out rapport_accord.md --csv details.csv

--ref   : annotations de l'annotateur initial
--other : annotations du contrôleur (2e annotateur indépendant, ou version corrigée)
Pour chaque classe et chaque page présente des deux côtés :
  accord si les deux boîtes existent et IoU >= --iou (0.8 par défaut, seuil du rapport de contrôle ; 0.5 pour comparer à mAP@0,5) ; sinon désaccord (IoU faible, boîte manquante ou en trop).
Une page « corrigée » = au moins un désaccord. Le taux de corrections par annotateur utilise la colonne
annotateur du registre. Si une classe a plusieurs boîtes sur une page, seule la première est comparée (avertissement).
Aucune image lue : uniquement des fichiers .txt.
"""
import argparse
import csv
import re
from collections import defaultdict
from pathlib import Path


def load_classes(path):
    names = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(\d+)\s*:\s*([A-Za-z_]+)", line)
        if m:
            names[int(m.group(1))] = m.group(2)
    return names


def read_boxes(path):
    boxes, multi = {}, False
    if not path or not path.exists():
        return boxes, multi
    for line in path.read_text(encoding="utf-8").splitlines():
        p = line.split()
        if len(p) != 5:
            continue
        try:
            cid = int(p[0]); xc, yc, w, h = map(float, p[1:])
        except ValueError:
            continue
        if cid in boxes:
            multi = True
            continue
        boxes[cid] = (xc - w / 2, yc - h / 2, xc + w / 2, yc + h / 2)
    return boxes, multi


def iou(a, b):
    ix = max(0.0, min(a[2], b[2]) - max(a[0], b[0]))
    iy = max(0.0, min(a[3], b[3]) - max(a[1], b[1]))
    inter = ix * iy
    union = (a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter
    return inter / union if union > 0 else 0.0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ref", required=True)
    ap.add_argument("--other", required=True)
    ap.add_argument("--classes", required=True)
    ap.add_argument("--registre")
    ap.add_argument("--iou", type=float, default=0.8)
    ap.add_argument("--out", default="rapport_accord.md")
    ap.add_argument("--csv", default="details_accord.csv")
    ap.add_argument("--attendu", type=int, default=1, help="nombre minimal de pages à comparer")
    a = ap.parse_args()

    names = load_classes(a.classes)
    ref_dir, oth_dir = Path(a.ref), Path(a.other)
    stems = sorted({p.stem for p in ref_dir.glob("*.txt") if p.name != "classes.txt"} &
                   {p.stem for p in oth_dir.glob("*.txt") if p.name != "classes.txt"})
    only_ref = len({p.stem for p in ref_dir.glob("*.txt")} - set(stems)) - (1 if (ref_dir / "classes.txt").exists() else 0)

    if len(stems) < max(1, a.attendu):
        raise SystemExit(f"ARRET : {len(stems)} page(s) comparée(s), {max(1, a.attendu)} attendue(s) au minimum")

    annot = {}
    if a.registre:
        with open(a.registre, encoding="utf-8") as f:
            annot = {r["document_id"]: r["annotateur"] for r in csv.DictReader(f)}

    per_class = {c: {"n": 0, "accord": 0, "iou_sum": 0.0, "iou_n": 0, "manquant": 0, "en_trop": 0} for c in names}
    per_ann = defaultdict(lambda: {"pages": 0, "corrigees": 0})
    detail, warns, pages_corr = [], [], 0

    for s in stems:
        rb, m1 = read_boxes(ref_dir / f"{s}.txt")
        ob, m2 = read_boxes(oth_dir / f"{s}.txt")
        if m1 or m2:
            warns.append(f"{s}: plusieurs boîtes pour une même classe (seule la 1re est comparée)")
        corrected = False
        for c in names:
            if c not in rb and c not in ob:
                continue
            st = per_class[c]; st["n"] += 1
            if c in rb and c in ob:
                v = iou(rb[c], ob[c]); st["iou_sum"] += v; st["iou_n"] += 1
                ok = v >= a.iou
                st["accord"] += ok
                detail.append([s, names[c], f"{v:.3f}", "accord" if ok else "iou_faible"])
            elif c in rb:
                st["en_trop"] += 1; ok = False
                detail.append([s, names[c], "", "boite_absente_chez_controleur"])
            else:
                st["manquant"] += 1; ok = False
                detail.append([s, names[c], "", "boite_manquante_chez_annotateur"])
            corrected |= not ok
        pages_corr += corrected
        who = annot.get(s, "(non renseigné)")
        per_ann[who]["pages"] += 1; per_ann[who]["corrigees"] += corrected

    with open(a.csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["document_id", "classe", "iou", "resultat"]); w.writerows(detail)

    tot_n = sum(v["n"] for v in per_class.values()); tot_ok = sum(v["accord"] for v in per_class.values())
    L = ["# Rapport d'accord / corrections des annotations", "",
         f"- Pages comparées : **{len(stems)}** (présentes des deux côtés) ; seuil IoU : **{a.iou}**",
         f"- Pages avec au moins une correction : **{pages_corr}** ({100 * pages_corr / max(1, len(stems)):.1f} %)",
         f"- Accord global (zones comparées) : **{tot_ok}/{tot_n}** ({100 * tot_ok / max(1, tot_n):.1f} %)"]
    if only_ref > 0:
        L.append(f"- Pages annotées seulement d'un côté (ignorées) : {only_ref}")
    L += ["", "## Par classe", "", "| Classe | Zones comparées | Accord (IoU≥seuil) | IoU moyen | Boîte manquante (annotateur) | Boîte en trop (annotateur) |", "|---|---|---|---|---|---|"]
    for c, st in per_class.items():
        mi = st["iou_sum"] / st["iou_n"] if st["iou_n"] else float("nan")
        rate = f"{st['accord']}/{st['n']} ({100 * st['accord'] / st['n']:.1f} %)" if st["n"] else "-"
        L.append(f"| {names[c]} | {st['n']} | {rate} | {mi:.3f} | {st['manquant']} | {st['en_trop']} |")
    L += ["", "## Taux de corrections par annotateur", "", "| Annotateur | Pages | Pages corrigées | Taux |", "|---|---|---|---|"]
    for who, v in sorted(per_ann.items()):
        L.append(f"| {who} | {v['pages']} | {v['corrigees']} | {100 * v['corrigees'] / v['pages']:.1f} % |")
    if warns:
        L += ["", "## Avertissements", ""] + [f"- {w}" for w in warns]
    L += ["", "_Lecture : un taux de corrections élevé sur une classe indique une règle de boîte ambiguë à clarifier avec 1.3._"]
    Path(a.out).write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L))


if __name__ == "__main__":
    main()
