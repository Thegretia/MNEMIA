"""Évaluation locale de la détection : AP@0,5 par classe, mAP@0,5, et réglage des seuils.

    # mesure sur la validation
    python eval_map.py --annotations annotations.json --predictions predictions_detection_val.json \
        --split <splits>/val.json
    # + réglage des seuils par classe (max F1 à IoU 0,5) écrits dans configs/seuils_detecteur.json
    python eval_map.py ... --tune configs/seuils_detecteur.json

C'est un outil de travail du sous-axe 1.3. Le chiffre officiel (objectif O3 : mAP@0,5 ≥ 0,40)
est celui du script commun metrics.py du sous-axe 3.4, calculé sur le même predictions.json.
Méthode : AP interpolée sur 101 points de rappel (comme COCO et Ultralytics), une vérité terrain
ne pouvant être appariée qu'une fois ; un document sans boîte d'une classe ne compte pas dans
le dénominateur de cette classe, mais une prédiction sur ce document y est un faux positif.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLASSES, iou_xywh, load_annotations, load_json, load_split_ids, save_json  # noqa: E402

from commun.corpus import VERS_MINUSCULES, boite_xywh  # noqa: E402


def _matches(gt: dict, preds: list[dict], label: str, iou_thr: float):
    """Renvoie (scores, vrais_positifs, nombre_de_vérités) pour une classe."""
    scores, tps, n_gt = [], [], 0
    for doc_id, g in gt.items():
        g_boxes = [b["bbox"] for b in g.get("boites", []) if b["label"] == label]
        n_gt += len(g_boxes)
        p_boxes = sorted((b for b in preds.get(doc_id, []) if b["label"] == label), key=lambda b: -b["score"])
        used = set()
        for pb in p_boxes:
            best_j, best_iou = -1, 0.0
            for j, gb in enumerate(g_boxes):
                if j in used:
                    continue
                v = iou_xywh(pb["bbox"], gb)
                if v > best_iou:
                    best_j, best_iou = j, v
            ok = best_iou >= iou_thr
            if ok:
                used.add(best_j)
            scores.append(pb["score"])
            tps.append(ok)
    return np.array(scores), np.array(tps, dtype=bool), n_gt


def average_precision(scores, tps, n_gt) -> float:
    if n_gt == 0:
        return float("nan")
    if len(scores) == 0:
        return 0.0
    order = np.argsort(-scores, kind="stable")
    tp = np.cumsum(tps[order])
    fp = np.cumsum(~tps[order])
    recall = tp / n_gt
    precision = tp / np.maximum(tp + fp, 1e-9)
    # enveloppe décroissante de la précision, puis 101 points de rappel
    mpre = np.concatenate([[1.0], precision, [0.0]])
    mrec = np.concatenate([[0.0], recall, [1.0]])
    mpre = np.flip(np.maximum.accumulate(np.flip(mpre)))
    x = np.linspace(0, 1, 101)
    return float(np.trapezoid(np.interp(x, mrec, mpre), x))


def best_threshold(scores, tps, n_gt) -> tuple[float, float, float, float]:
    """Seuil maximisant F1 ; renvoie (seuil, précision, rappel, F1)."""
    best = (0.5, 0.0, 0.0, 0.0)
    for t in sorted(set(np.round(scores, 4).tolist())):
        keep = scores >= t
        tp = int(tps[keep].sum())
        fp = int(keep.sum()) - tp
        p = tp / max(tp + fp, 1)
        r = tp / max(n_gt, 1)
        f1 = 2 * p * r / max(p + r, 1e-9)
        if f1 > best[3]:
            best = (float(t), p, r, f1)
    return best


def lire_predictions(predictions: Path) -> dict[str, list[dict]]:
    """predictions.json au contrat de la chaîne (bloc detection) ou ancienne liste -> {doc_id: boîtes internes}."""
    data = load_json(predictions)
    if isinstance(data, dict) and "documents" in data:
        return {d["doc_id"]: [{"label": VERS_MINUSCULES[b["classe"]], "bbox": boite_xywh(b),
                               "score": b.get("confiance", 1.0)} for b in d.get("detection", {}).get("boites", [])]
                for d in data["documents"] if "detection" in d}
    return {p["doc_id"]: p.get("boites", []) for p in data}


def evaluate(annotations: Path, predictions: Path, split: Path | None, iou_thr: float = 0.5,
             split_nom: str | None = None):
    gt = load_annotations(annotations)
    gt = {k: v for k, v in gt.items() if v.get("boites")}  # page « autre » : aucune vérité à retrouver
    if split:
        ids = set(load_split_ids(split, split_nom))
        gt = {k: v for k, v in gt.items() if k in ids}
    preds = {k: v for k, v in lire_predictions(predictions).items() if k in gt}
    manquants = sorted(set(gt) - set(preds))
    par_classe = {}
    for label in CLASSES:
        s, t, n = _matches(gt, preds, label, iou_thr)
        par_classe[label] = {"ap": average_precision(s, t, n), "n_verites": n, "n_predictions": int(len(s)),
                             "seuil_f1": best_threshold(s, t, n)}
    aps = [v["ap"] for v in par_classe.values() if not np.isnan(v["ap"])]
    return {"map50": float(np.mean(aps)) if aps else 0.0, "par_classe": par_classe,
            "n_pages": len(gt), "pages_sans_prediction": manquants}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--annotations", type=Path, required=True)
    p.add_argument("--predictions", type=Path, required=True)
    p.add_argument("--split", type=Path, help="splits/<split>.json ou decoupage.json")
    p.add_argument("--split-nom", default=None, help="avec decoupage.json : entrainement ou validation (défaut)")
    p.add_argument("--iou", type=float, default=0.5)
    p.add_argument("--tune", type=Path, help="écrit les seuils par classe (max F1) dans ce fichier JSON")
    p.add_argument("--out", type=Path, help="écrit le rapport complet en JSON")
    a = p.parse_args()

    r = evaluate(a.annotations, a.predictions, a.split, a.iou, a.split_nom)
    print(f"Pages évaluées : {r['n_pages']}  (sans prédiction : {len(r['pages_sans_prediction'])})")
    print(f"{'classe':<12}{'AP@0.5':>8}{'vérités':>9}{'seuil':>8}{'P':>6}{'R':>6}{'F1':>6}")
    for label, v in r["par_classe"].items():
        t, pr, rc, f1 = v["seuil_f1"]
        print(f"{label:<12}{v['ap']:>8.3f}{v['n_verites']:>9}{t:>8.3f}{pr:>6.2f}{rc:>6.2f}{f1:>6.2f}")
    print(f"mAP@{a.iou:g} = {r['map50']:.3f}   (seuil v1.0 : 0,40 ; repli si < 0,20 en validation le jeudi 17 à midi)")
    if a.tune:
        save_json({k: round(v["seuil_f1"][0], 4) for k, v in r["par_classe"].items()}, a.tune)
        print(f"Seuils écrits dans {a.tune}")
    if a.out:
        save_json(r, a.out)


if __name__ == "__main__":
    main()
