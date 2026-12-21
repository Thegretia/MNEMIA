"""Grille d'évaluation par classe et analyse des seuils de confiance de la détection — tâche J3 d'EVENGUE Philomène.

Apparie les boîtes prédites aux boîtes de référence par ``doc_id`` et IoU, calcule précision, rappel, F1 et AP@0,5
par classe, et balaie une grille de seuils de confiance (meilleur seuil global et par classe).

Entrées de la chaîne (normalisées le 18/12) :
- prédictions : ``resultats/1_3_detection/predictions_validation_<détecteur>.json`` (``{doc_id: [boîtes]}``) ou un
  ``predictions.json`` au contrat (bloc ``detection``) ; boîtes en pixels ``x0, y0, x1, y1``, classes ``THEME``… ;
- vérité : ``annotations.json`` de la chaîne (mémoires du pli de validation) ; les coordonnées sont normalisées
  par la largeur et la hauteur de la page annotée.

Sorties : ``resultats/1_3_detection/grille_seuils_<détecteur>/`` (``grille_metriques_par_classe.csv``,
``analyse_seuils_confiance.json``, ``resume_evaluation_classes.txt``), sans identifiant de document.

Usage, depuis ``ai-service/axe1`` (MNEMIA_AXE1_DONNEES défini) :
    python -m sous_axe_1_3_detection.evaluation_zones_yolo --detecteur heuristique
"""

from __future__ import annotations

import csv
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

# Mapping figé des 4 classes de détection YOLOv8n
CLASS_NAMES: dict[int, str] = {
    0: "THEME",
    1: "AUTEURS",
    2: "ENCADRANTS",
    3: "ANNEE",
}


@dataclass
class BoxRecord:
    """Boîte normalisée en coordonnées coins [x1, y1, x2, y2] dans [0, 1]."""

    doc_id: str
    class_id: int
    bbox_xyxy: tuple[float, float, float, float]
    confidence: float = 1.0  # 1.0 pour la vérité terrain


def yolo_to_xyxy(xc: float, yc: float, w: float, h: float) -> tuple[float, float, float, float]:
    """Convertit une boîte YOLO [xc, yc, w, h] normalisée en [x1, y1, x2, y2]."""
    x1 = max(0.0, min(1.0, xc - w / 2.0))
    y1 = max(0.0, min(1.0, yc - h / 2.0))
    x2 = max(0.0, min(1.0, xc + w / 2.0))
    y2 = max(0.0, min(1.0, yc + h / 2.0))
    return (x1, y1, x2, y2)


def compute_iou_xyxy(
    box_a: tuple[float, float, float, float],
    box_b: tuple[float, float, float, float],
) -> float:
    """Calcule l'Intersection over Union (IoU) entre deux boîtes [x1, y1, x2, y2]."""
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b

    inter_x1 = max(ax1, bx1)
    inter_y1 = max(ay1, by1)
    inter_x2 = min(ax2, bx2)
    inter_y2 = min(ay2, by2)

    inter_w = max(0.0, inter_x2 - inter_x1)
    inter_h = max(0.0, inter_y2 - inter_y1)
    inter_area = inter_w * inter_h
    if inter_area <= 0.0:
        return 0.0

    area_a = max(0.0, ax2 - ax1) * max(0.0, ay2 - ay1)
    area_b = max(0.0, bx2 - bx1) * max(0.0, by2 - by1)
    union_area = area_a + area_b - inter_area
    return float(inter_area / union_area) if union_area > 0.0 else 0.0


def compute_ap_voc(recalls: np.ndarray, precisions: np.ndarray) -> float:
    """Calcule l'AP (interpolation enveloppe décroissante, style VOC/COCO)."""
    if recalls.size == 0:
        return 0.0
    mrec = np.concatenate(([0.0], recalls, [1.0]))
    mpre = np.concatenate(([0.0], precisions, [0.0]))
    for i in range(mpre.size - 2, -1, -1):
        mpre[i] = max(mpre[i], mpre[i + 1])
    idx = np.where(mrec[1:] != mrec[:-1])[0]
    return float(np.sum((mrec[idx + 1] - mrec[idx]) * mpre[idx + 1]))


def match_detections_for_class(
    preds: list[BoxRecord],
    gts: list[BoxRecord],
    iou_threshold: float = 0.5,
) -> tuple[np.ndarray, np.ndarray, int]:
    """
    Apparie les prédictions d'une classe aux boîtes GT par doc_id et confiance décroissante.
    Retourne (tp_flags, fp_flags, total_gt).
    """
    total_gt = len(gts)
    if not preds:
        return np.array([], dtype=np.float64), np.array([], dtype=np.float64), total_gt

    # Indexe les GT par document pour empêcher tout appariement inter-documents
    gt_by_doc: dict[str, list[tuple[float, float, float, float]]] = defaultdict(list)
    for g in gts:
        gt_by_doc[g.doc_id].append(g.bbox_xyxy)
    matched_gt: dict[str, list[bool]] = {doc_id: [False] * len(boxes) for doc_id, boxes in gt_by_doc.items()}

    # Trie les prédictions par confiance décroissante
    preds_sorted = sorted(preds, key=lambda p: p.confidence, reverse=True)
    tp = np.zeros(len(preds_sorted), dtype=np.float64)
    fp = np.zeros(len(preds_sorted), dtype=np.float64)

    for i, p in enumerate(preds_sorted):
        doc_gts = gt_by_doc.get(p.doc_id, [])
        if not doc_gts:
            fp[i] = 1.0
            continue

        best_iou = -1.0
        best_j = -1
        for j, g_box in enumerate(doc_gts):
            if matched_gt[p.doc_id][j]:
                continue
            iou = compute_iou_xyxy(p.bbox_xyxy, g_box)
            if iou > best_iou:
                best_iou = iou
                best_j = j

        if best_j >= 0 and best_iou >= iou_threshold:
            matched_gt[p.doc_id][best_j] = True
            tp[i] = 1.0
        else:
            fp[i] = 1.0

    return tp, fp, total_gt


def evaluate_class_at_threshold(
    preds: list[BoxRecord],
    gts: list[BoxRecord],
    conf_threshold: float,
    iou_threshold: float = 0.5,
) -> dict[str, Any]:
    """Calcule TP, FP, FN, Précision, Rappel, F1 et AP@0,5 pour une classe à un seuil donné."""
    # AP@0,5 se calcule sur l'ensemble des prédictions triées par confiance
    tp_all, fp_all, total_gt = match_detections_for_class(preds, gts, iou_threshold=iou_threshold)
    if tp_all.size > 0 and total_gt > 0:
        cum_tp = np.cumsum(tp_all)
        cum_fp = np.cumsum(fp_all)
        recalls_curve = cum_tp / total_gt
        precisions_curve = cum_tp / np.maximum(cum_tp + cum_fp, 1e-12)
        ap_05 = compute_ap_voc(recalls_curve, precisions_curve)
    else:
        ap_05 = 0.0

    # Métriques discrètes au seuil de confiance demandé
    filtered_preds = [p for p in preds if p.confidence >= conf_threshold]
    tp_f, fp_f, _ = match_detections_for_class(filtered_preds, gts, iou_threshold=iou_threshold)
    tp_count = int(np.sum(tp_f))
    fp_count = int(np.sum(fp_f))
    fn_count = max(0, total_gt - tp_count)

    precision = tp_count / (tp_count + fp_count) if (tp_count + fp_count) > 0 else 0.0
    recall = tp_count / total_gt if total_gt > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return {
        "conf_threshold": round(float(conf_threshold), 4),
        "gt_count": total_gt,
        "pred_count": len(filtered_preds),
        "tp": tp_count,
        "fp": fp_count,
        "fn": fn_count,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "ap_0_5": round(ap_05, 4),
    }


def build_evaluation_grid(
    predictions: list[BoxRecord],
    ground_truths: list[BoxRecord],
    thresholds: list[float] | None = None,
    iou_threshold: float = 0.5,
    map_target: float = 0.40,
    output_dir: str | Path = "grille_evaluation_zones",
) -> dict[str, Any]:
    """
    Génère la grille complète des métriques par classe et par seuil de confiance,
    choisit le meilleur seuil global et par classe, et exporte CSV + JSON + TXT.
    """
    if thresholds is None:
        thresholds = [round(float(t), 2) for t in np.linspace(0.05, 0.95, 19)]

    grid_rows: list[dict[str, Any]] = []
    best_per_class: dict[str, dict[str, Any]] = {}
    ap_per_class: dict[str, float] = {}

    for class_id, class_name in CLASS_NAMES.items():
        cls_preds = [p for p in predictions if p.class_id == class_id]
        cls_gts = [g for g in ground_truths if g.class_id == class_id]

        class_metrics_at_th: list[dict[str, Any]] = []
        for th in thresholds:
            m = evaluate_class_at_threshold(cls_preds, cls_gts, th, iou_threshold=iou_threshold)
            row = {"class_id": class_id, "class_name": class_name, **m}
            grid_rows.append(row)
            class_metrics_at_th.append(row)

        ap_per_class[class_name] = class_metrics_at_th[0]["ap_0_5"] if class_metrics_at_th else 0.0
        best_row = max(
            class_metrics_at_th,
            key=lambda r: (r["f1"], r["precision"], r["recall"], -abs(r["conf_threshold"] - 0.5)),
        )
        best_per_class[class_name] = best_row

    # Synthèse globale par seuil
    global_by_threshold: list[dict[str, Any]] = []
    for th in thresholds:
        subset = [r for r in grid_rows if r["conf_threshold"] == round(float(th), 4)]
        mean_p = float(np.mean([r["precision"] for r in subset]))
        mean_r = float(np.mean([r["recall"] for r in subset]))
        mean_f1 = float(np.mean([r["f1"] for r in subset]))
        map_05 = float(np.mean([r["ap_0_5"] for r in subset]))
        global_by_threshold.append(
            {
                "conf_threshold": round(float(th), 4),
                "macro_precision": round(mean_p, 4),
                "macro_recall": round(mean_r, 4),
                "macro_f1": round(mean_f1, 4),
                "mAP_0_5": round(map_05, 4),
            }
        )

    best_global = max(
        global_by_threshold,
        key=lambda g: (g["macro_f1"], g["macro_precision"], g["macro_recall"], -abs(g["conf_threshold"] - 0.5)),
    )
    map_05_global = float(np.mean(list(ap_per_class.values())))
    target_reached = map_05_global >= map_target

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Export CSV de la grille d'évaluation par classe
    csv_path = out_dir / "grille_metriques_par_classe.csv"
    fieldnames = [
        "class_id",
        "class_name",
        "conf_threshold",
        "gt_count",
        "pred_count",
        "tp",
        "fp",
        "fn",
        "precision",
        "recall",
        "f1",
        "ap_0_5",
    ]
    with csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(grid_rows)

    summary = {
        "iou_threshold": iou_threshold,
        "map_target": map_target,
        "mAP_0_5_global": round(map_05_global, 4),
        "target_reached": target_reached,
        "fallback_recommended": not target_reached,
        "ap_0_5_par_classe": ap_per_class,
        "meilleur_seuil_global": best_global,
        "meilleur_seuil_par_classe": best_per_class,
        "grille_globale": global_by_threshold,
    }
    json_path = out_dir / "analyse_seuils_confiance.json"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    # Rapport texte synthétique
    verdict_cible = "ATTEINTE" if target_reached else "FALLBACK À DOCUMENTER"
    lines = [
        "=" * 74,
        "GRILLE D'ÉVALUATION PAR CLASSE & ANALYSE DES SEUILS (YOLOv8n)",
        "=" * 74,
        f"mAP@0,5 global       : {map_05_global:.4f} (cible >= {map_target:.2f} -> {verdict_cible})",
        f"Seuil global retenu  : {best_global['conf_threshold']:.2f} (F1={best_global['macro_f1']:.4f}, "
        f"P={best_global['macro_precision']:.4f}, R={best_global['macro_recall']:.4f})",
        "",
        "--- MEILLEUR SEUIL PAR CLASSE ---",
    ]
    for cls_name, info in best_per_class.items():
        lines.append(
            f"  * {cls_name:<10} | conf={info['conf_threshold']:.2f} | AP@0.5={info['ap_0_5']:.4f} "
            f"| F1={info['f1']:.4f} | P={info['precision']:.4f} | R={info['recall']:.4f} "
            f"| TP={info['tp']} FP={info['fp']} FN={info['fn']}"
        )
    lines.append("=" * 74)
    txt_path = out_dir / "resume_evaluation_classes.txt"
    txt_path.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))

    return summary


def boites_chaine(boites: list[dict[str, Any]], doc_id: str, largeur: float, hauteur: float, verite: bool) -> list[BoxRecord]:
    """Boîtes du contrat (pixels, classes THEME…) -> BoxRecord normalisés dans [0, 1]."""
    ids = {nom: k for k, nom in CLASS_NAMES.items()}
    return [
        BoxRecord(
            doc_id,
            ids[b["classe"]],
            (b["x0"] / largeur, b["y0"] / hauteur, b["x1"] / largeur, b["y1"] / hauteur),
            confidence=1.0 if verite else float(b.get("confiance", 1.0)),
        )
        for b in boites
    ]


def lire_predictions_chaine(chemin: Path) -> dict[str, list[dict[str, Any]]]:
    """``{doc_id: [boîtes]}`` (résultats de experiences_detection) ou predictions.json au contrat."""
    contenu = json.loads(Path(chemin).read_text(encoding="utf-8"))
    if isinstance(contenu, dict) and isinstance(contenu.get("documents"), list):
        return {d["doc_id"]: d.get("detection", {}).get("boites", []) for d in contenu["documents"]}
    return dict(contenu)


def entrees_depuis_chaine(predictions: Path, config=None) -> tuple[list[BoxRecord], list[BoxRecord]]:
    """Prédictions et vérité des mémoires du pli de validation, normalisées par la taille de la page."""
    from commun.config import charger_configuration
    from commun.corpus import charger_corpus, du_split

    config = config or charger_configuration()
    memoires = [d for d in du_split(charger_corpus(config), "validation") if d.label == "memoire"]
    lues = lire_predictions_chaine(predictions)
    preds: list[BoxRecord] = []
    verite: list[BoxRecord] = []
    for d in memoires:
        verite += boites_chaine(list(d.boites), d.doc_id, d.largeur, d.hauteur, True)
        preds += boites_chaine(lues.get(d.doc_id, []), d.doc_id, d.largeur, d.hauteur, False)
    return preds, verite


def main(argv: list[str] | None = None) -> int:
    import argparse

    from commun.config import RACINE_AXE1, charger_configuration

    config = charger_configuration()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--detecteur", default="heuristique", help="suffixe de predictions_validation_<détecteur>.json")
    ap.add_argument("--predictions", type=Path, help="fichier de prédictions (remplace --detecteur)")
    ap.add_argument("--sortie", type=Path)
    a = ap.parse_args(argv)
    dossier = RACINE_AXE1 / "resultats" / "1_3_detection"
    chemin = a.predictions or dossier / f"predictions_validation_{a.detecteur}.json"
    preds, verite = entrees_depuis_chaine(chemin, config)
    detection = config.section("detection")
    resume = build_evaluation_grid(
        preds,
        verite,
        iou_threshold=float(detection["seuil_iou"]),
        map_target=float(detection["map_cible"]),
        output_dir=a.sortie or dossier / f"grille_seuils_{a.detecteur}",
    )
    return 0 if resume["target_reached"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
