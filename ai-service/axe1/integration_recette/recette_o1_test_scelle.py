"""Recette finale O1 : consolidation de la fusion figée sur le test scellé — tâche J5 d'EVENGUE Philomène.

Vérifie l'intégrité (verrou et SHA-256) de ``fusion_seuil_config.json``, applique la fusion et la calibration
figées sur la validation aux scores finaux des branches image et texte, alignés par ``doc_id``, puis mesure le
rappel O1 (cible 0,85) et la matrice de confusion. Aucun paramètre n'est réajusté sur le test.

Entrées de la chaîne (normalisées le 18/12) :
- ``resultats/1_2_classification/fusion_seuil_validation/fusion_seuil_config.json`` (tâche J2) ;
- les sorties conservées par ``evaluer_test_scelle.py`` après l'unique ouverture, dans le dossier privé
  ``<données>/scelle/evaluation_<version>/`` : ``predictions.json`` (``classification.score_cnn`` et
  ``score_texte``) et ``documents.json`` du test (``label``). L'archive n'est jamais rouverte ici.

Garde-fous : autorisation explicite et nom de la personne qui autorise ; ``journal_ouverture.json`` présent
(l'ouverture a eu lieu par ``evaluer_test_scelle.py``, une seule fois).

Sorties : le détail par document (identifiants du test) reste dans le dossier privé ; un résumé sans identifiant
est publié dans ``resultats/recette/rapport_o1_fusion_figee.json``.

Usage, depuis ``ai-service/axe1``, après ``evaluer_test_scelle`` :
    python -m integration_recette.recette_o1_test_scelle --autorise-par "Nom" --version v0.5.0
"""

from __future__ import annotations

import csv
import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

# Cible de rappel final O1 définie pour la recette
TARGET_RECALL_O1: float = 0.85


@dataclass
class RecetteO1Config:
    """Configuration figée chargée depuis fusion_seuil_config.json."""

    positive_class: str
    negative_class: str
    weight_cnn: float
    weight_gru: float
    bias: float
    calibration_method: str
    platt_a: float
    platt_b: float
    isotonic_x: list[float] | None
    isotonic_y: list[float] | None
    threshold: float
    locked: bool
    config_sha256: str


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Sigmoïde stable numériquement."""
    x_safe = np.clip(np.asarray(x, dtype=np.float64), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x_safe))


def _calculer_sha256_config(cfg_dict: dict[str, Any]) -> str:
    """Recalcule l'empreinte SHA-256 canonique pour contrôler l'intégrité du fichier figé."""
    copie = {k: v for k, v in cfg_dict.items() if k != "config_sha256"}
    payload = json.dumps(copie, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def charger_et_verifier_config_figee(config_path: str | Path) -> RecetteO1Config:
    """
    Charge `fusion_seuil_config.json` et vérifie qu'il est verrouillé (`locked=True`)
    et intact (SHA-256 conforme) avant d'ouvrir le test scellé.
    """
    path = Path(config_path)
    if not path.exists():
        raise FileNotFoundError(f"Configuration figée introuvable : {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("locked", False):
        raise ValueError(f"Refus : {path} n'est pas verrouillé (`locked=false`).")

    sha_stocke = str(data.get("config_sha256", ""))
    sha_calcule = _calculer_sha256_config(data)
    if sha_stocke != sha_calcule:
        raise ValueError(f"Intégrité compromise pour {path} : SHA-256 attendu={sha_stocke}, calculé={sha_calcule}.")

    return RecetteO1Config(
        positive_class=str(data.get("positive_class", "memoire")),
        negative_class=str(data.get("negative_class", "autre")),
        weight_cnn=float(data.get("weight_cnn", 0.5)),
        weight_gru=float(data.get("weight_gru", 0.5)),
        bias=float(data.get("bias", 0.0)),
        calibration_method=str(data.get("calibration_method", "platt")),
        platt_a=float(data.get("platt_a", 1.0)),
        platt_b=float(data.get("platt_b", 0.0)),
        isotonic_x=data.get("isotonic_x"),
        isotonic_y=data.get("isotonic_y"),
        threshold=float(data.get("threshold", 0.5)),
        locked=bool(data.get("locked", True)),
        config_sha256=sha_stocke,
    )


def _charger_scores_par_doc_id(path: str | Path, score_key: str) -> dict[str, float]:
    """
    Charge un fichier JSON de scores par `doc_id`.
    Accepte :
      - une liste d'objets `[{"doc_id": "...", "<score_key>": 0.8}, ...]`,
      - un dictionnaire `{"doc_001": 0.8, ...}` ou `{"doc_001": {"score": 0.8}}`.
    """
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        for container in ("predictions", "scores", "documents", "records"):
            if isinstance(raw.get(container), list):
                raw = raw[container]
                break

    mapping: dict[str, float] = {}
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            doc_id = str(item.get("doc_id") or item.get("document_id") or "").strip()
            if not doc_id:
                continue
            if isinstance(item.get("classification"), dict):  # predictions.json au contrat de la chaîne
                item = {"doc_id": doc_id, **item["classification"]}
            val = item.get(score_key)
            if val is None and "score" in item:
                val = item["score"]
            mapping[doc_id] = float(val) if val is not None else float("nan")
    elif isinstance(raw, dict):
        for doc_id, val in raw.items():
            did = str(doc_id).strip()
            if isinstance(val, dict):
                v = val.get(score_key, val.get("score", float("nan")))
                mapping[did] = float(v) if v is not None else float("nan")
            else:
                mapping[did] = float(val) if val is not None else float("nan")
    else:
        raise ValueError(f"Format JSON non supporté dans {path}.")

    return mapping


def _charger_labels_gt(path: str | Path, positive_class: str = "memoire") -> dict[str, int]:
    """Charge la vérité terrain binaire (`1` = classe positive, `0` = autre) par `doc_id`."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(raw, dict):
        for container in ("labels", "documents", "records", "items"):
            if isinstance(raw.get(container), list):
                raw = raw[container]
                break

    gt: dict[str, int] = {}
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            doc_id = str(item.get("doc_id") or item.get("document_id") or "").strip()
            if not doc_id:
                continue
            lbl = item.get("label", item.get("document_type", item.get("y_true")))
            if isinstance(lbl, (int, float)) and not isinstance(lbl, bool):
                gt[doc_id] = int(lbl)
            else:
                gt[doc_id] = 1 if str(lbl).strip().lower() == positive_class.lower() else 0
    elif isinstance(raw, dict):
        for doc_id, lbl in raw.items():
            did = str(doc_id).strip()
            if isinstance(lbl, (int, float)) and not isinstance(lbl, bool):
                gt[did] = int(lbl)
            else:
                gt[did] = 1 if str(lbl).strip().lower() == positive_class.lower() else 0
    else:
        raise ValueError(f"Format JSON de vérité terrain non supporté : {path}")

    return gt


def _fusionner_et_calibrer(
    cnn_scores: np.ndarray,
    gru_scores: np.ndarray,
    cfg: RecetteO1Config,
) -> tuple[np.ndarray, np.ndarray]:
    """Applique la fusion figée (avec redistribution si modalité absente) puis la calibration."""
    cnn_ok = np.isfinite(cnn_scores)
    gru_ok = np.isfinite(gru_scores)

    cnn_clean = np.clip(np.where(cnn_ok, cnn_scores, 0.5), 0.0, 1.0)
    gru_clean = np.clip(np.where(gru_ok, gru_scores, 0.5), 0.0, 1.0)

    total_w = max(cfg.weight_cnn + cfg.weight_gru, 1e-12)
    w_cnn = cfg.weight_cnn / total_w
    w_gru = cfg.weight_gru / total_w

    fused = np.empty_like(cnn_clean, dtype=np.float64)
    for i in range(len(fused)):
        if cnn_ok[i] and gru_ok[i]:
            fused[i] = w_cnn * cnn_clean[i] + w_gru * gru_clean[i] + cfg.bias
        elif cnn_ok[i]:
            fused[i] = cnn_clean[i] + cfg.bias
        elif gru_ok[i]:
            fused[i] = gru_clean[i] + cfg.bias
        else:
            fused[i] = 0.5
    fused = np.clip(fused, 0.0, 1.0)

    if cfg.calibration_method == "none":
        calibrated = fused
    elif cfg.calibration_method == "platt":
        calibrated = _sigmoid(cfg.platt_a * fused + cfg.platt_b)
    elif cfg.calibration_method == "isotonic":
        if not cfg.isotonic_x or not cfg.isotonic_y:
            raise ValueError("Paramètres isotoniques manquants dans la configuration figée.")
        calibrated = np.interp(
            fused,
            np.asarray(cfg.isotonic_x, dtype=np.float64),
            np.asarray(cfg.isotonic_y, dtype=np.float64),
        )
    else:
        raise ValueError(f"Méthode de calibration inconnue : {cfg.calibration_method!r}")

    return fused, np.clip(calibrated, 0.0, 1.0)


def evaluer_recette_o1_test_scelle(
    config_path: str | Path,
    cnn_test_path: str | Path,
    gru_test_path: str | Path,
    gt_test_path: str | Path,
    output_dir: str | Path = "recette_o1_test_scelle",
    autorisation_ouverture_test: bool = False,
    autorise_par: str = "",
    cnn_score_key: str = "score_cnn",
    gru_score_key: str = "score_texte",
    target_recall: float = TARGET_RECALL_O1,
) -> dict[str, Any]:
    """
    Exécute la consolidation de la fusion et la mesure du rappel final O1
    sur le test scellé UNIQUEMENT après autorisation explicite.
    """
    if not autorisation_ouverture_test:
        raise PermissionError(
            "Ouverture du test scellé refusée : passez `autorisation_ouverture_test=True` "
            "et renseignez `autorise_par` après validation du responsable technique."
        )
    if not autorise_par.strip():
        raise ValueError("Le champ `autorise_par` est obligatoire pour tracer l'ouverture du test scellé.")

    cfg = charger_et_verifier_config_figee(config_path)
    cnn_map = _charger_scores_par_doc_id(cnn_test_path, cnn_score_key)
    gru_map = _charger_scores_par_doc_id(gru_test_path, gru_score_key)
    gt_map = _charger_labels_gt(gt_test_path, positive_class=cfg.positive_class)

    doc_ids = sorted(gt_map.keys())
    missing_cnn = [d for d in doc_ids if d not in cnn_map]
    missing_gru = [d for d in doc_ids if d not in gru_map]
    orphan_preds = sorted((set(cnn_map.keys()) | set(gru_map.keys())) - set(gt_map.keys()))

    y_true = np.array([gt_map[d] for d in doc_ids], dtype=np.int64)
    s_cnn = np.array([cnn_map.get(d, float("nan")) for d in doc_ids], dtype=np.float64)
    s_gru = np.array([gru_map.get(d, float("nan")) for d in doc_ids], dtype=np.float64)

    fused_scores, calibrated_probs = _fusionner_et_calibrer(s_cnn, s_gru, cfg)
    y_pred = (calibrated_probs >= cfg.threshold).astype(np.int64)

    tp = int(np.sum((y_true == 1) & (y_pred == 1)))
    fp = int(np.sum((y_true == 0) & (y_pred == 1)))
    tn = int(np.sum((y_true == 0) & (y_pred == 0)))
    fn = int(np.sum((y_true == 1) & (y_pred == 0)))

    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / len(y_true) if len(y_true) > 0 else 0.0
    brier = float(np.mean((calibrated_probs - y_true) ** 2))

    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Journal détaillé par doc_id (utile pour la revue d'erreurs et l'intégration)
    detail_rows: list[dict[str, Any]] = []
    errors_rows: list[dict[str, Any]] = []
    for i, did in enumerate(doc_ids):
        yt = int(y_true[i])
        yp = int(y_pred[i])
        if yt == 1 and yp == 1:
            outcome = "TP"
        elif yt == 0 and yp == 1:
            outcome = "FP"
        elif yt == 0 and yp == 0:
            outcome = "TN"
        else:
            outcome = "FN"

        row = {
            "doc_id": did,
            "score_cnn": None if not np.isfinite(s_cnn[i]) else round(float(s_cnn[i]), 6),
            "score_gru": None if not np.isfinite(s_gru[i]) else round(float(s_gru[i]), 6),
            "score_fusionne_brut": round(float(fused_scores[i]), 6),
            "probabilite_calibree": round(float(calibrated_probs[i]), 6),
            "y_true": yt,
            "y_pred": yp,
            "label_pred": cfg.positive_class if yp == 1 else cfg.negative_class,
            "outcome": outcome,
        }
        detail_rows.append(row)
        if outcome in {"FP", "FN"}:
            errors_rows.append(row)

    with (out_dir / "predictions_test_scelle.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(detail_rows[0].keys()) if detail_rows else ["doc_id"])
        writer.writeheader()
        writer.writerows(detail_rows)

    with (out_dir / "erreurs_o1_test_scelle.csv").open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(errors_rows[0].keys()) if errors_rows else ["doc_id"])
        writer.writeheader()
        writer.writerows(errors_rows)

    report = {
        "livrable": "Rapport O1 et matrice de confusion",
        "responsable": "EVENGUE Philomene",
        "timestamp_utc": datetime.now(UTC).isoformat(),
        "autorise_par": autorise_par.strip(),
        "config_sha256": cfg.config_sha256,
        "threshold_fige": cfg.threshold,
        "target_recall_o1": target_recall,
        "target_reached": recall >= target_recall,
        "alignement": {
            "n_documents_gt": len(doc_ids),
            "missing_cnn": missing_cnn,
            "missing_gru": missing_gru,
            "orphan_predictions": orphan_preds,
        },
        "matrice_confusion": {
            "labels_ordre": [cfg.negative_class, cfg.positive_class],
            "matrix_2x2": [[tn, fp], [fn, tp]],
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "tp": tp,
        },
        "metriques": {
            "recall_o1": round(recall, 4),
            "precision": round(precision, 4),
            "specificity": round(specificity, 4),
            "f1_score": round(f1, 4),
            "accuracy": round(accuracy, 4),
            "brier_score": round(brier, 4),
        },
        "erreurs_count": {"fp": fp, "fn": fn, "total": fp + fn},
    }
    (out_dir / "rapport_o1_test_scelle.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = [
        "=" * 74,
        "RAPPORT O1 — RECETTE FINALE SUR TEST SCELLÉ (MOBILENETV3 + GRU)",
        "=" * 74,
        f"Autorisé par          : {autorise_par.strip()}",
        f"SHA-256 config figée  : {cfg.config_sha256[:16]}...",
        f"Seuil figé appliqué   : {cfg.threshold:.4f}",
        f"Documents évalués      : {len(doc_ids)} (manquants CNN={len(missing_cnn)}, GRU={len(missing_gru)})",
        f"Rappel final O1       : {recall:.2%} (cible >= {target_recall:.0%} -> "
        f"{'ATTEINTE' if recall >= target_recall else 'NON ATTEINTE'})",
        f"Précision / F1 / Acc  : {precision:.4f} / {f1:.4f} / {accuracy:.4f} (Brier={brier:.4f})",
        "",
        "--- MATRICE DE CONFUSION (lignes=réel, colonnes=prédit) ---",
        f"                  pred={cfg.negative_class:<8} pred={cfg.positive_class:<8}",
        f"  réel={cfg.negative_class:<8}   TN={tn:<6}         FP={fp:<6}",
        f"  réel={cfg.positive_class:<8}   FN={fn:<6}         TP={tp:<6}",
        "=" * 74,
    ]
    texte = "\n".join(lines)
    (out_dir / "rapport_o1_test_scelle.txt").write_text(texte, encoding="utf-8")
    print(texte)

    return report


def resume_public(rapport: dict[str, Any]) -> dict[str, Any]:
    """Rapport sans identifiant de document du test : les listes d'alignement deviennent des effectifs."""
    public = {k: v for k, v in rapport.items() if k != "alignement"}
    public["alignement"] = {k: (len(v) if isinstance(v, list) else v) for k, v in rapport["alignement"].items()}
    return public


def main(argv: list[str] | None = None) -> int:
    import argparse

    from commun.config import RACINE_AXE1, charger_configuration

    config = charger_configuration()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--autorise-par", required=True, help="nom de la personne qui autorise")
    ap.add_argument("--version", required=True)
    ap.add_argument(
        "--config",
        type=Path,
        default=RACINE_AXE1 / "resultats" / "1_2_classification" / "fusion_seuil_validation" / "fusion_seuil_config.json",
    )
    a = ap.parse_args(argv)
    if not (config.chemin("scelle") / "journal_ouverture.json").is_file():
        raise SystemExit("refus : le test n'a pas été ouvert par evaluer_test_scelle.py (journal d'ouverture absent)")
    dossier = config.chemin("scelle") / f"evaluation_{a.version}"
    rapport = evaluer_recette_o1_test_scelle(
        config_path=a.config,
        cnn_test_path=dossier / "predictions.json",
        gru_test_path=dossier / "predictions.json",
        gt_test_path=dossier / "documents.json",
        output_dir=dossier / "recette_o1",
        autorisation_ouverture_test=True,
        autorise_par=a.autorise_par,
        target_recall=float(config.section("classification")["rappel_objectif"]),
    )
    public = RACINE_AXE1 / "resultats" / "recette" / "rapport_o1_fusion_figee.json"
    public.write_text(json.dumps(resume_public(rapport), indent=2, ensure_ascii=False), encoding="utf-8")
    return 0 if rapport["target_reached"] else 1


def _demo() -> None:
    """Exemple local de vérification sur données fictives, conservé pour référence."""
    demo = Path("_demo_recette_o1")
    demo.mkdir(exist_ok=True)

    cfg_base = {
        "positive_class": "memoire",
        "negative_class": "autre",
        "weight_cnn": 0.45,
        "weight_gru": 0.55,
        "bias": 0.0,
        "calibration_method": "platt",
        "platt_a": 1.2,
        "platt_b": -0.1,
        "isotonic_x": None,
        "isotonic_y": None,
        "threshold": 0.45,
        "locked": True,
    }
    cfg_base["config_sha256"] = _calculer_sha256_config(cfg_base)
    cfg_file = demo / "fusion_seuil_config.json"
    cfg_file.write_text(json.dumps(cfg_base, indent=2), encoding="utf-8")

    cnn_file = demo / "scores_val (1).csv"
    gru_file = demo / "gru_test.json"
    gt_file = demo / "gt_test.json"

    cnn_file.write_text(
        json.dumps(
            [
                {"doc_id": "t1", "score_cnn": 0.85},
                {"doc_id": "t2", "score_cnn": 0.20},
                {"doc_id": "t3", "score_cnn": 0.72},
                {"doc_id": "t4", "score_cnn": 0.15},
            ]
        ),
        encoding="utf-8",
    )
    gru_file.write_text(
        json.dumps(
            [
                {"doc_id": "t1", "score_texte": 0.90},
                {"doc_id": "t2", "score_texte": 0.10},
                {"doc_id": "t3", "score_texte": 0.40},
                {"doc_id": "t4", "score_texte": 0.30},
            ]
        ),
        encoding="utf-8",
    )
    gt_file.write_text(
        json.dumps(
            [
                {"doc_id": "t1", "label": "memoire"},
                {"doc_id": "t2", "label": "autre"},
                {"doc_id": "t3", "label": "memoire"},
                {"doc_id": "t4", "label": "autre"},
            ]
        ),
        encoding="utf-8",
    )

    evaluer_recette_o1_test_scelle(
        config_path=cfg_file,
        cnn_test_path=cnn_file,
        gru_test_path=gru_file,
        gt_test_path=gt_file,
        output_dir=demo / "sortie",
        autorisation_ouverture_test=True,
        autorise_par="Responsable Technique / DASSI Riostelle",
    )


if __name__ == "__main__":
    raise SystemExit(main())
