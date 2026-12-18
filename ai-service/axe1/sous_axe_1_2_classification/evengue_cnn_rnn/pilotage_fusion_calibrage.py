from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np

CalibrationType = Literal["none", "platt", "isotonic"]
CriterionType = Literal["f1", "accuracy", "youden", "min_cost"]


@dataclass
class FusionSeuilConfig:
    """Paramètres figés après optimisation sur l'ensemble de validation."""

    positive_class: str = "memoire"
    negative_class: str = "autre"
    weight_cnn: float = 0.5
    weight_gru: float = 0.5
    bias: float = 0.0
    calibration_method: CalibrationType = "platt"
    platt_a: float = 1.0
    platt_b: float = 0.0
    isotonic_x: list[float] | None = None
    isotonic_y: list[float] | None = None
    threshold: float = 0.5
    criterion: CriterionType = "f1"
    cost_fp: float = 1.0
    cost_fn: float = 1.0
    validation_split: str = "validation"
    test_sealed: bool = True
    locked: bool = True
    config_sha256: str = ""
    justification: str = ""


def _calculer_sha256_config(cfg_dict: dict[str, Any]) -> str:
    """Calcule l'empreinte SHA-256 canonique des paramètres figés."""
    copie = {k: v for k, v in cfg_dict.items() if k != "config_sha256"}
    payload = json.dumps(copie, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def sauvegarder_config_figee(config: FusionSeuilConfig, chemin_json: str | Path) -> Path:
    """Enregistre `fusion_seuil_config.json` avec son verrou `locked=True` et son SHA-256."""
    path = Path(chemin_json)
    path.parent.mkdir(parents=True, exist_ok=True)

    config.locked = True
    config.test_sealed = True
    payload = asdict(config)
    payload["config_sha256"] = _calculer_sha256_config(payload)
    config.config_sha256 = payload["config_sha256"]

    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def charger_config_figee(chemin_json: str | Path, verifier_integrite: bool = True) -> FusionSeuilConfig:
    """
    Charge `fusion_seuil_config.json` et vérifie qu'il n'a pas été modifié
    depuis sa validation sur `validation`.
    """
    path = Path(chemin_json)
    if not path.exists():
        raise FileNotFoundError(f"Configuration figée introuvable : {path}")

    data = json.loads(path.read_text(encoding="utf-8"))
    if not data.get("locked", False):
        raise ValueError(f"La configuration {path} n'est pas marquée comme figée (`locked=false`).")

    empreinte_stockee = data.get("config_sha256", "")
    empreinte_calculee = _calculer_sha256_config(data)
    if verifier_integrite and empreinte_stockee != empreinte_calculee:
        raise ValueError(
            f"Intégrité compromise pour {path} : SHA-256 attendu={empreinte_stockee}, calculé={empreinte_calculee}."
        )

    champs_valides = {f for f in FusionSeuilConfig.__dataclass_fields__}
    nettoye = {k: v for k, v in data.items() if k in champs_valides}
    return FusionSeuilConfig(**nettoye)


def _sigmoid(x: np.ndarray) -> np.ndarray:
    """Sigmoïde stable numériquement."""
    x_safe = np.clip(np.asarray(x, dtype=np.float64), -40.0, 40.0)
    return 1.0 / (1.0 + np.exp(-x_safe))


def _clean_scores(
    scores: np.ndarray | list[float],
    fallback_value: float = 0.5,
) -> tuple[np.ndarray, np.ndarray]:
    """
    Nettoie un vecteur de scores :
    - repère les valeurs manquantes (NaN / inf / None),
    - remplace les valeurs manquantes par `fallback_value`,
    - borne proprement dans [0.0, 1.0].
    """
    arr = np.asarray(scores, dtype=np.float64).copy()
    valid_mask = np.isfinite(arr)
    if not np.all(valid_mask):
        arr[~valid_mask] = fallback_value
    arr = np.clip(arr, 0.0, 1.0)
    return arr, valid_mask


def fuse_multimodal_scores(
    score_cnn: np.ndarray | list[float],
    score_gru: np.ndarray | list[float],
    weight_cnn: float = 0.5,
    weight_gru: float = 0.5,
    bias: float = 0.0,
    missing_fallback: float = 0.5,
) -> tuple[np.ndarray, tuple[float, float]]:
    """Fusionne les scores MobileNetV3 (`score_cnn`) et GRU (`score_gru`) dans [0.0, 1.0]."""
    cnn_arr, cnn_ok = _clean_scores(score_cnn, fallback_value=missing_fallback)
    gru_arr, gru_ok = _clean_scores(score_gru, fallback_value=missing_fallback)

    if len(cnn_arr) != len(gru_arr):
        raise ValueError(
            f"Tailles incompatibles : score_cnn={len(cnn_arr)} vs score_gru={len(gru_arr)}."
        )
    if weight_cnn < 0.0 or weight_gru < 0.0:
        raise ValueError("Les poids de fusion doivent être positifs ou nuls.")

    total_w = float(weight_cnn + weight_gru)
    if total_w <= 0.0:
        raise ValueError("La somme de `weight_cnn` et `weight_gru` doit être > 0.")

    w_cnn = float(weight_cnn) / total_w
    w_gru = float(weight_gru) / total_w

    fused = np.zeros_like(cnn_arr, dtype=np.float64)
    for i in range(len(fused)):
        if cnn_ok[i] and gru_ok[i]:
            fused[i] = w_cnn * cnn_arr[i] + w_gru * gru_arr[i] + bias
        elif cnn_ok[i] and not gru_ok[i]:
            fused[i] = cnn_arr[i] + bias
        elif gru_ok[i] and not cnn_ok[i]:
            fused[i] = gru_arr[i] + bias
        else:
            fused[i] = missing_fallback

    return np.clip(fused, 0.0, 1.0), (w_cnn, w_gru)


def fit_platt(
    scores: np.ndarray,
    y_true: np.ndarray,
    steps: int = 300,
    lr: float = 0.05,
    l2: float = 1e-4,
) -> tuple[float, float]:
    """Ajuste un calibrage de Platt sur l'ensemble de validation uniquement."""
    s = np.asarray(scores, dtype=np.float64)
    y = np.asarray(y_true, dtype=np.float64)

    a, b = 1.0, 0.0
    for _ in range(steps):
        probs = _sigmoid(a * s + b)
        err = probs - y
        grad_a = float(np.mean(err * s)) + l2 * a
        grad_b = float(np.mean(err))
        a -= lr * grad_a
        b -= lr * grad_b
        if max(abs(grad_a), abs(grad_b)) < 1e-7:
            break
    return float(a), float(b)


def fit_isotonic(scores: np.ndarray, y_true: np.ndarray) -> tuple[list[float], list[float]]:
    """Ajuste une calibration monotone croissante (PAVA) sur la validation."""
    s = np.asarray(scores, dtype=np.float64)
    y = np.asarray(y_true, dtype=np.float64)

    order = np.argsort(s, kind="mergesort")
    s_sorted = s[order]
    y_sorted = y[order]

    blocks: list[list[float]] = []
    for xv, yv in zip(s_sorted, y_sorted):
        blocks.append([float(yv), 1.0, float(xv), float(xv)])
        while len(blocks) >= 2:
            prev_mean = blocks[-2][0] / blocks[-2][1]
            curr_mean = blocks[-1][0] / blocks[-1][1]
            if prev_mean > curr_mean:
                prev_b = blocks[-2]
                curr_b = blocks[-1]
                merged = [
                    prev_b[0] + curr_b[0],
                    prev_b[1] + curr_b[1],
                    min(prev_b[2], curr_b[2]),
                    max(prev_b[3], curr_b[3]),
                ]
                blocks.pop()
                blocks[-1] = merged
            else:
                break

    x_pts = [0.5 * (b[2] + b[3]) for b in blocks]
    y_pts = [float(np.clip(b[0] / b[1], 0.0, 1.0)) for b in blocks]
    return x_pts, y_pts


def calibrate_scores(scores: np.ndarray, config: FusionSeuilConfig) -> np.ndarray:
    """Applique la calibration figée à un vecteur de scores."""
    s, _ = _clean_scores(scores)
    if config.calibration_method == "none":
        return s
    if config.calibration_method == "platt":
        return _sigmoid(config.platt_a * s + config.platt_b)
    if config.calibration_method == "isotonic":
        if not config.isotonic_x or not config.isotonic_y:
            raise ValueError("Paramètres isotoniques manquants.")
        return np.interp(
            s,
            np.asarray(config.isotonic_x, dtype=np.float64),
            np.asarray(config.isotonic_y, dtype=np.float64),
        )
    raise ValueError(f"Méthode de calibration inconnue : {config.calibration_method!r}")


def evaluate_at_threshold(
    y_true: np.ndarray,
    probs: np.ndarray,
    threshold: float,
    cost_fp: float = 1.0,
    cost_fn: float = 1.0,
) -> dict[str, Any]:
    """Calcule les métriques de classification et de calibration à un seuil donné."""
    y = np.asarray(y_true, dtype=np.int64)
    p = np.clip(np.asarray(probs, dtype=np.float64), 0.0, 1.0)
    pred = (p >= threshold).astype(np.int64)

    tp = int(np.sum((y == 1) & (pred == 1)))
    fp = int(np.sum((y == 0) & (pred == 1)))
    tn = int(np.sum((y == 0) & (pred == 0)))
    fn = int(np.sum((y == 1) & (pred == 0)))

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    specificity = tn / (tn + fp) if (tn + fp) > 0 else 0.0
    f1 = (2.0 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0
    accuracy = (tp + tn) / len(y) if len(y) > 0 else 0.0
    youden = recall + specificity - 1.0
    weighted_cost = fp * cost_fp + fn * cost_fn

    brier = float(np.mean((p - y) ** 2))
    eps = 1e-12
    p_clip = np.clip(p, eps, 1.0 - eps)
    log_loss = float(-np.mean(y * np.log(p_clip) + (1.0 - y) * np.log(1.0 - p_clip)))

    return {
        "threshold": round(float(threshold), 4),
        "tp": tp,
        "fp": fp,
        "tn": tn,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "specificity": round(specificity, 4),
        "f1": round(f1, 4),
        "accuracy": round(accuracy, 4),
        "youden_j": round(youden, 4),
        "weighted_cost": round(float(weighted_cost), 4),
        "brier_score": round(brier, 4),
        "log_loss": round(log_loss, 4),
    }


def choose_threshold_on_validation(
    y_val: np.ndarray,
    probs_val: np.ndarray,
    criterion: CriterionType = "f1",
    cost_fp: float = 1.0,
    cost_fn: float = 1.0,
    min_precision: float | None = None,
    min_recall: float | None = None,
    grid_points: int = 181,
) -> tuple[float, dict[str, Any], list[dict[str, Any]]]:
    """Sélectionne le seuil optimal sur `validation` selon `criterion`."""
    thresholds = np.linspace(0.05, 0.95, grid_points)
    all_rows: list[dict[str, Any]] = []
    feasible: list[tuple[tuple[float, float], dict[str, Any]]] = []
    fallback: list[tuple[tuple[float, float], dict[str, Any]]] = []

    for th in thresholds:
        m = evaluate_at_threshold(y_val, probs_val, float(th), cost_fp=cost_fp, cost_fn=cost_fn)
        all_rows.append(m)

        if criterion == "f1":
            primary = m["f1"]
        elif criterion == "accuracy":
            primary = m["accuracy"]
        elif criterion == "youden":
            primary = m["youden_j"]
        elif criterion == "min_cost":
            primary = -m["weighted_cost"]
        else:
            raise ValueError(f"Critère inconnu : {criterion!r}")

        rank_key = (primary, m["f1"] - 0.01 * abs(m["threshold"] - 0.5))
        fallback.append((rank_key, m))

        ok_p = (min_precision is None) or (m["precision"] >= min_precision)
        ok_r = (min_recall is None) or (m["recall"] >= min_recall)
        if ok_p and ok_r:
            feasible.append((rank_key, m))

    pool = feasible if feasible else fallback
    _, best = max(pool, key=lambda x: x[0])
    best = dict(best)
    best["constraints_met"] = bool(feasible)
    return float(best["threshold"]), best, all_rows


def piloter_sur_validation(
    doc_ids_val: list[str],
    score_cnn_val: np.ndarray | list[float],
    score_gru_val: np.ndarray | list[float],
    y_val: np.ndarray | list[int],
    weight_cnn: float = 0.5,
    weight_gru: float = 0.5,
    bias: float = 0.0,
    calibration_method: CalibrationType = "platt",
    criterion: CriterionType = "f1",
    cost_fp: float = 1.0,
    cost_fn: float = 1.0,
    min_precision: float | None = None,
    min_recall: float | None = None,
    output_dir: str | Path = "sorties_fusion_validation",
    overwrite_locked_config: bool = False,
) -> dict[str, Any]:
    """
    Pilote fusion + calibration + choix du seuil sur `validation` uniquement,
    puis fige `fusion_seuil_config.json` (avec SHA-256).
    """
    out = Path(output_dir)
    config_path = out / "fusion_seuil_config.json"
    if config_path.exists() and not overwrite_locked_config:
        raise FileExistsError(
            f"{config_path} existe déjà et est figé. "
            "Passez `overwrite_locked_config=True` uniquement pour re-valider volontairement sur validation."
        )

    y_arr = np.asarray(y_val, dtype=np.int64)
    if len(doc_ids_val) != len(y_arr):
        raise ValueError("`doc_ids_val` et `y_val` doivent avoir la même longueur.")
    if set(np.unique(y_arr)) - {0, 1}:
        raise ValueError("`y_val` doit contenir uniquement 0 (`autre`) ou 1 (`memoire`).")

    fused_val, (w_cnn, w_gru) = fuse_multimodal_scores(
        score_cnn=score_cnn_val,
        score_gru=score_gru_val,
        weight_cnn=weight_cnn,
        weight_gru=weight_gru,
        bias=bias,
    )

    platt_a, platt_b = 1.0, 0.0
    iso_x, iso_y = None, None
    if calibration_method == "platt":
        platt_a, platt_b = fit_platt(fused_val, y_arr)
    elif calibration_method == "isotonic":
        iso_x, iso_y = fit_isotonic(fused_val, y_arr)
    elif calibration_method != "none":
        raise ValueError(f"Méthode de calibration non gérée : {calibration_method!r}")

    cfg = FusionSeuilConfig(
        weight_cnn=w_cnn,
        weight_gru=w_gru,
        bias=float(bias),
        calibration_method=calibration_method,
        platt_a=platt_a,
        platt_b=platt_b,
        isotonic_x=iso_x,
        isotonic_y=iso_y,
        threshold=0.5,
        criterion=criterion,
        cost_fp=cost_fp,
        cost_fn=cost_fn,
    )

    calibrated_val = calibrate_scores(fused_val, cfg)
    best_th, best_metrics, grid = choose_threshold_on_validation(
        y_val=y_arr,
        probs_val=calibrated_val,
        criterion=criterion,
        cost_fp=cost_fp,
        cost_fn=cost_fn,
        min_precision=min_precision,
        min_recall=min_recall,
    )
    cfg.threshold = best_th

    cnn_clean, _ = _clean_scores(score_cnn_val)
    gru_clean, _ = _clean_scores(score_gru_val)
    m_cnn = evaluate_at_threshold(y_arr, cnn_clean, best_th, cost_fp=cost_fp, cost_fn=cost_fn)
    m_gru = evaluate_at_threshold(y_arr, gru_clean, best_th, cost_fp=cost_fp, cost_fn=cost_fn)
    m_raw_050 = evaluate_at_threshold(y_arr, fused_val, 0.50, cost_fp=cost_fp, cost_fn=cost_fn)

    justification = (
        f"Seuil retenu à {best_th:.4f} sur validation (n={len(y_arr)}) via le critère '{criterion}' "
        f"(poids CNN={w_cnn:.2f}, GRU={w_gru:.2f}, calibration='{calibration_method}', "
        f"coûts FP={cost_fp}/FN={cost_fn}) : F1={best_metrics['f1']:.4f}, "
        f"précision={best_metrics['precision']:.4f}, rappel={best_metrics['recall']:.4f}, "
        f"Brier={best_metrics['brier_score']:.4f}."
    )
    cfg.justification = justification

    sauvegarder_config_figee(cfg, config_path)

    rapport = {
        "split": "validation",
        "n_samples": int(len(y_arr)),
        "positive_rate": round(float(np.mean(y_arr)), 4),
        "config_path": str(config_path),
        "config": asdict(cfg),
        "comparison": {
            "cnn_only_at_selected_threshold": m_cnn,
            "gru_only_at_selected_threshold": m_gru,
            "fused_uncalibrated_at_0_50": m_raw_050,
            "fused_calibrated_at_selected_threshold": best_metrics,
        },
        "justification": justification,
        "grid_sample": grid[::10],
    }
    (out / "rapport_fusion_validation.json").write_text(
        json.dumps(rapport, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    texte_rapport = "\n".join([
        "=" * 74,
        "FUSION, CALIBRATION ET CHOIX DU SEUIL — VALIDATION (MOBILENETV3 + GRU)",
        "=" * 74,
        f"Échantillons validation : {len(y_arr)}",
        f"Poids fusion          : CNN={w_cnn:.2f} | GRU={w_gru:.2f} | biais={bias:.4f}",
        f"Calibration           : {calibration_method}",
        f"Seuil retenu          : {best_th:.4f}",
        f"Config figée          : {config_path} (SHA-256={cfg.config_sha256[:12]}...)",
        "",
        "--- JUSTIFICATION ---",
        justification,
        "",
        "--- COMPARAISON DES BRANCHES AU SEUIL RETENU ---",
        f"  MobileNetV3 seul : F1={m_cnn['f1']:.4f} | P={m_cnn['precision']:.4f} | R={m_cnn['recall']:.4f} | Brier={m_cnn['brier_score']:.4f}",
        f"  GRU seul         : F1={m_gru['f1']:.4f} | P={m_gru['precision']:.4f} | R={m_gru['recall']:.4f} | Brier={m_gru['brier_score']:.4f}",
        f"  Fusion calibrée  : F1={best_metrics['f1']:.4f} | P={best_metrics['precision']:.4f} | R={best_metrics['recall']:.4f} | Brier={best_metrics['brier_score']:.4f}",
        f"  Matrice conf.    : TP={best_metrics['tp']}, FP={best_metrics['fp']}, TN={best_metrics['tn']}, FN={best_metrics['fn']}",
        "=" * 74,
    ])
    (out / "justification_seuil.txt").write_text(texte_rapport, encoding="utf-8")
    print(texte_rapport)

    return rapport


def appliquer_fusion_et_seuil(
    doc_ids: list[str],
    score_cnn: np.ndarray | list[float],
    score_gru: np.ndarray | list[float],
    config: FusionSeuilConfig | str | Path,
    split_name: str = "validation",
    allow_sealed_test: bool = False,
) -> list[dict[str, Any]]:
    """
    Applique la configuration figée (`FusionSeuilConfig` ou chemin vers `fusion_seuil_config.json`)
    sans modifier aucun paramètre. Bloque l'accès au split `test` tant que `allow_sealed_test=False`.
    """
    cfg = charger_config_figee(config) if isinstance(config, (str, Path)) else config
    if not cfg.locked:
        raise ValueError("Refus d'inférence : la configuration n'est pas figée.")

    if split_name.strip().lower() == "test" and not allow_sealed_test:
        raise PermissionError(
            "Le split `test` est scellé. Passez `allow_sealed_test=True` uniquement lors de "
            "l'évaluation finale dédiée, sans ré-ajuster aucun paramètre."
        )

    fused, _ = fuse_multimodal_scores(
        score_cnn=score_cnn,
        score_gru=score_gru,
        weight_cnn=cfg.weight_cnn,
        weight_gru=cfg.weight_gru,
        bias=cfg.bias,
    )
    calibrated = calibrate_scores(fused, cfg)
    preds = (calibrated >= cfg.threshold).astype(int)

    sortie: list[dict[str, Any]] = []
    for did, s_raw, p_cal, yhat in zip(doc_ids, fused, calibrated, preds):
        sortie.append({
            "doc_id": did,
            "score_fusionne_brut": round(float(s_raw), 6),
            "probabilite_calibree": round(float(p_cal), 6),
            "prediction_binaire": int(yhat),
            "label_pred": cfg.positive_class if yhat == 1 else cfg.negative_class,
        })
    return sortie


if __name__ == "__main__":
    # Exemple de test local (à remplacer par les vrais scores de validation CNN/GRU et labels)
    rng = np.random.default_rng(123)
    n = 200
    ids = [f"doc_{i:04d}" for i in range(n)]
    y = rng.integers(0, 2, size=n)
    s_cnn = np.clip(y * 0.55 + rng.normal(0.25, 0.20, size=n), 0.0, 1.0)
    s_gru = np.clip(y * 0.65 + rng.normal(0.20, 0.18, size=n), 0.0, 1.0)

    piloter_sur_validation(
        doc_ids_val=ids,
        score_cnn_val=s_cnn,
        score_gru_val=s_gru,
        y_val=y,
        weight_cnn=0.45,
        weight_gru=0.55,
        calibration_method="platt",
        criterion="f1",
        cost_fp=1.0,
        cost_fn=1.2,
    )