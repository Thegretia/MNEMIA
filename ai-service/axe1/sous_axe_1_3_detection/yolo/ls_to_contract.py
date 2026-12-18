"""Export JSON de Label Studio -> annotations.json (format du contrat) + découpage train/val/test.

Dépannage du sous-axe 1.3 en attendant le script d'export officiel du sous-axe 1.1 :
dès que celui-ci existe, c'est lui qui fait foi.

    python ls_to_contract.py --export export_label_studio.json --out <annotations.json> \
        --splits-dir <splits> --seed 42

Découpage 70/15/15 par page, graine fixe. --group-by-pdf garde les pages d'un même PDF ensemble.
Ne pas écraser des splits déjà publiés par 1.1 : utiliser --no-splits dans ce cas.
"""
from __future__ import annotations

import argparse
import random
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLASSES, doc_id_du_fichier, load_json, save_json  # noqa: E402

from commun.corpus import MOTIF_DOC_ID  # noqa: E402


def doc_id_of(task: dict) -> str:
    data = task.get("data", {})
    if data.get("doc_id"):
        return data["doc_id"]
    # sinon, nom de fichier de l'image sans extension (Label Studio peut préfixer un hash « abcd1234-… »)
    chemin = str(data.get("image", "")).split("?d=")[-1]
    return doc_id_du_fichier(chemin) or re.sub(r"^[0-9a-f]{8}-", "", Path(chemin).stem)


def convert(export: list[dict]) -> tuple[list[dict], list[str]]:
    out, warnings = [], []
    for task in export:
        doc_id = doc_id_of(task)
        if not MOTIF_DOC_ID.match(doc_id):
            warnings.append(f"{doc_id} : identifiant hors contrat (attendu MNM-XXXXXX)")
        anns = [a for a in task.get("annotations", []) if not a.get("was_cancelled")]
        if not anns:
            warnings.append(f"{doc_id} : pas encore annoté")
            continue
        res = anns[-1].get("result", [])  # dernière annotation soumise
        boxes, textes, W, H = {}, {}, None, None
        for r in res:
            v = r.get("value", {})
            if r.get("type") == "rectanglelabels":
                label = v["rectanglelabels"][0]
                if label not in CLASSES:
                    warnings.append(f"{doc_id} : classe inconnue {label}")
                    continue
                W, H = r["original_width"], r["original_height"]
                bbox = [round(v["x"] / 100 * W), round(v["y"] / 100 * H),
                        round(v["width"] / 100 * W), round(v["height"] / 100 * H)]
                if label in boxes:
                    warnings.append(f"{doc_id} : deux boîtes « {label} », seule la plus grande est gardée")
                    if bbox[2] * bbox[3] <= boxes[label]["bbox"][2] * boxes[label]["bbox"][3]:
                        continue
                boxes[label] = {"label": label, "bbox": bbox, "_id": r.get("id")}
            elif r.get("type") == "textarea":
                textes[r.get("id")] = " ".join(v.get("text", []))
        if W is None:
            # page annotée sans aucune boîte : un document « autre » ou une page vide
            warnings.append(f"{doc_id} : aucune boîte (document « autre » ?) ignoré")
            continue
        boites = []
        for label in CLASSES:
            if label in boxes:
                b = boxes[label]
                entry = {"label": label, "bbox": b["bbox"]}
                if textes.get(b["_id"]):
                    entry["texte"] = textes[b["_id"]]
                boites.append(entry)
        out.append({"doc_id": doc_id, "largeur": W, "hauteur": H, "boites": boites})
    return out, warnings


def split_by_source(doc_ids: list[str], seed: int, parts=(0.70, 0.15, 0.15),
                    group_by_pdf: bool = False) -> dict[str, list[str]]:
    """Découpage aléatoire reproductible. Avec group_by_pdf, toutes les pages d'un même PDF
    restent dans le même jeu (utile si un PDF = un mémoire et qu'on garde plusieurs pages)."""
    groups = defaultdict(list)
    for d in doc_ids:
        groups[re.sub(r"_p\d+$", "", d) if group_by_pdf else d].append(d)
    keys = sorted(groups)
    random.Random(seed).shuffle(keys)
    names = ("train", "val", "test")
    splits = {k: [] for k in names}
    n = len(doc_ids)
    for k in keys:
        # on remplit le jeu le plus en retard sur sa part cible
        target = max(names, key=lambda s: parts[names.index(s)] * n - len(splits[s]))
        splits[target] += groups[k]
    return splits


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--export", type=Path, required=True, help="fichier JSON exporté depuis Label Studio")
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--splits-dir", type=Path)
    p.add_argument("--no-splits", action="store_true")
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--group-by-pdf", action="store_true", help="garder toutes les pages d'un PDF dans le même jeu")
    a = p.parse_args()

    ann, warnings = convert(load_json(a.export))
    save_json(ann, a.out)
    cnt = Counter(b["label"] for e in ann for b in e["boites"])
    print(f"{len(ann)} pages annotées -> {a.out} ; boîtes : {dict(cnt)}")
    for w in warnings:
        print("  ATTENTION", w)
    if a.splits_dir and not a.no_splits:
        s = split_by_source([e["doc_id"] for e in ann], a.seed, group_by_pdf=a.group_by_pdf)
        for name, ids in s.items():
            save_json(ids, a.splits_dir / f"{name}.json")
        print("Découpage :", {k: len(v) for k, v in s.items()}, "->", a.splits_dir)
        print("Le jeu test ne sert qu'une fois, à la fin : ne jamais le convertir pour l'entraînement.")


if __name__ == "__main__":
    main()
