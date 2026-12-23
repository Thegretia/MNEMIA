"""Entraîne YOLOv8n sur les 4 zones bibliographiques.

    python sous_axe_1_3_detection/yolo/train_yolo.py --config configs/yolo.yaml --imgsz 640   (depuis ai-service/axe1)

Écrit les poids retenus dans sous_axe_1_3_detection/yolo/weights/detecteur_yolov8n.pt et affiche leur SHA-256
(à reporter dans weights.lock.json). Reprendre après une coupure : --resume runs/.../last.pt
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
MODELES = HERE  # runs/ et weights/ sont dans sous_axe_1_3_detection/yolo/ (ignorés par Git)
RACINE_AXE1 = HERE.parents[1]  # configs/ est à la racine de ai-service/axe1


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, default=RACINE_AXE1 / "configs" / "yolo.yaml")
    p.add_argument("--data", type=Path, required=True, help="data.yaml produit par contract_to_yolo.py")
    p.add_argument("--imgsz", type=int)
    p.add_argument("--epochs", type=int)
    p.add_argument("--batch", type=int)
    p.add_argument("--seed", type=int)
    p.add_argument("--device", default=None, help="0 pour le GPU, cpu sinon (auto par défaut)")
    p.add_argument("--project", type=Path, default=MODELES / "runs")
    p.add_argument("--name", default="yolov8n_zones")
    p.add_argument("--resume", type=Path, help="last.pt d'un entraînement interrompu")
    p.add_argument("--weights-out", type=Path, default=MODELES / "weights" / "detecteur_yolov8n.pt")
    a = p.parse_args()

    from ultralytics import YOLO  # import tardif : --help marche sans ultralytics

    if a.resume:
        YOLO(str(a.resume)).train(resume=True)
        return

    cfg = yaml.safe_load(a.config.read_text(encoding="utf-8"))
    model_name = cfg.pop("model", "yolov8n.pt")
    for k in ("imgsz", "epochs", "batch", "seed"):
        if getattr(a, k) is not None:
            cfg[k] = getattr(a, k)
    if a.device is not None:
        cfg["device"] = a.device

    t0 = time.time()
    model = YOLO(model_name)
    model.train(data=str(a.data.resolve()), project=str(a.project.resolve()), name=a.name, exist_ok=True, **cfg)
    duree = time.time() - t0

    best = Path(model.trainer.best)
    a.weights_out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(best, a.weights_out)
    empreinte = sha256(a.weights_out)
    a.weights_out.with_name(a.weights_out.name + ".sha256").write_text(empreinte + "\n", encoding="utf-8")
    info = {
        "poids": str(a.weights_out),
        "sha256": empreinte,
        "taille_mo": round(a.weights_out.stat().st_size / 1e6, 2),
        "duree_entrainement_s": round(duree),
        "config": {"model": model_name, **cfg},
        "data": str(a.data),
        "metriques_ultralytics": {k: float(v) for k, v in (model.trainer.metrics or {}).items()},
    }
    (a.weights_out.with_suffix(".json")).write_text(json.dumps(info, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(info, indent=2, ensure_ascii=False))
    print("\nRappel : la mAP officielle est celle de metrics.py (3.4) sur predictions.json, pas celle d'Ultralytics.")


if __name__ == "__main__":
    main()
