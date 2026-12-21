#!/usr/bin/env python3
"""Entraine YOLOv8n sur chaque variante (meme seed/hyperparametres) et compare mAP@0,5 sur VALIDATION.
Necessite : pip install ultralytics. Usage : python comparer_variantes.py --variantes variantes/ --epochs 30"""
import argparse, json
from pathlib import Path
from ultralytics import YOLO

ap = argparse.ArgumentParser(); ap.add_argument("--variantes", default="variantes"); ap.add_argument("--epochs", type=int, default=30)
ap.add_argument("--imgsz", type=int, default=640); a = ap.parse_args(); res = {}
for d in sorted(Path(a.variantes).iterdir()):
    if not (d / "data.yaml").exists(): continue
    m = YOLO("yolov8n.pt"); m.train(data=str(d / "data.yaml"), epochs=a.epochs, imgsz=a.imgsz, seed=42, project="runs_variantes", name=d.name, exist_ok=True, verbose=False)
    r = m.val(data=str(d / "data.yaml")); res[d.name] = {"mAP50": float(r.box.map50), "mAP50_95": float(r.box.map)}
    print(d.name, res[d.name])
Path("comparatif_variantes_yolo.json").write_text(json.dumps(res, indent=2))
