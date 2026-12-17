"""Outils partagés du sous-axe 1.3 : classes, lecture du contrat, conversions de boîtes.

Le contrat (cahier des charges v5.0, §8) exprime les boîtes en pixels sous la forme
[x, y, w, h] (coin haut-gauche, largeur, hauteur) sur la page rendue à 200 dpi.
YOLO attend des coordonnées normalisées [cx, cy, w, h] dans [0, 1].
"""
from __future__ import annotations

import json
from pathlib import Path

# L'ordre fixe l'indice de classe YOLO : ne pas le changer après le premier entraînement.
CLASSES = ["titre", "auteurs", "encadrants", "annee"]
CLASS_TO_ID = {c: i for i, c in enumerate(CLASSES)}
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".webp", ".bmp")


def load_json(path: str | Path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_json(obj, path: str | Path) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)


def load_annotations(path: str | Path) -> dict[str, dict]:
    """Charge annotations.json et renvoie {doc_id: entrée}.

    Accepte une liste d'entrées ou un objet {"documents": [...]}, pour suivre
    le schéma gelé du sous-axe 1.1 sans dépendre de son enveloppe exacte.
    """
    data = load_json(path)
    if isinstance(data, dict):
        data = data.get("documents") or data.get("annotations") or list(data.values())
    return {d["doc_id"]: d for d in data}


def load_split_ids(path: str | Path) -> list[str]:
    """Lit splits/<split>.json : liste d'identifiants, liste d'objets, ou {"doc_ids": [...]}."""
    data = load_json(path)
    if isinstance(data, dict):
        data = data.get("doc_ids") or data.get("documents") or []
    return [d["doc_id"] if isinstance(d, dict) else str(d) for d in data]


def find_image(images_dir: str | Path, doc_id: str) -> Path | None:
    images_dir = Path(images_dir)
    for ext in IMAGE_EXTS:
        for cand in (images_dir / f"{doc_id}{ext}", images_dir / f"{doc_id}{ext.upper()}"):
            if cand.exists():
                return cand
    return None


def xywh_to_yolo(bbox, img_w: int, img_h: int) -> tuple[float, float, float, float]:
    """[x, y, w, h] en pixels -> [cx, cy, w, h] normalisés, bornés à l'image."""
    x, y, w, h = map(float, bbox)
    x0, y0 = max(0.0, x), max(0.0, y)
    x1, y1 = min(float(img_w), x + w), min(float(img_h), y + h)
    w, h = max(0.0, x1 - x0), max(0.0, y1 - y0)
    return ((x0 + w / 2) / img_w, (y0 + h / 2) / img_h, w / img_w, h / img_h)


def xyxy_to_xywh(x0: float, y0: float, x1: float, y1: float) -> list[int]:
    return [int(round(x0)), int(round(y0)), int(round(x1 - x0)), int(round(y1 - y0))]


def iou_xywh(a, b) -> float:
    ax0, ay0, aw, ah = a
    bx0, by0, bw, bh = b
    ix = max(0.0, min(ax0 + aw, bx0 + bw) - max(ax0, bx0))
    iy = max(0.0, min(ay0 + ah, by0 + bh) - max(ay0, by0))
    inter = ix * iy
    union = aw * ah + bw * bh - inter
    return inter / union if union > 0 else 0.0
