"""Outils partagés du sous-axe 1.3 : classes, lecture du contrat, conversions de boîtes.

Deux formats d'annotations sont lus, et ramenés au même format interne
({doc_id, largeur, hauteur, boites: [{label, bbox: [x, y, w, h]}]}) :

* le contrat de la chaîne (``annotations.json`` de ``construire_corpus``, identifiants MNM-XXXXXX) :
  coins x0, y0, x1, y1 et classes THEME, AUTEURS, ENCADRANTS, ANNEE, page 1 rendue au dpi_rendu ;
* le format du cahier des charges v5.0 (§8) : [x, y, w, h] et classes titre, auteurs, encadrants, annee.

YOLO attend des coordonnées normalisées [cx, cy, w, h] dans [0, 1].
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from commun.corpus import VERS_MINUSCULES, boite_xywh, doc_id_depuis_nom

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


def depuis_contrat_chaine(entree: dict) -> dict:
    """Entrée du contrat de la chaîne -> format interne ([x, y, w, h], classes en minuscules)."""
    return {
        "doc_id": entree["doc_id"],
        "label": entree.get("label"),
        "largeur": entree["largeur"],
        "hauteur": entree["hauteur"],
        "boites": [{"label": VERS_MINUSCULES[b["classe"]], "bbox": boite_xywh(b)} for b in entree["boites"]],
    }


def load_annotations(path: str | Path) -> dict[str, dict]:
    """Charge annotations.json (contrat de la chaîne ou cahier des charges) et renvoie {doc_id: entrée}."""
    data = load_json(path)
    if isinstance(data, dict):
        data = data.get("documents") or data.get("annotations") or list(data.values())
    entrees = [depuis_contrat_chaine(d) if any("classe" in b for b in d.get("boites", [])) else d for d in data]
    return {d["doc_id"]: d for d in entrees}


SPLITS_DECOUPAGE = {"train": "entrainement", "val": "validation"}


def load_split_ids(path: str | Path, split: str | None = None) -> list[str]:
    """Identifiants d'un split.

    * ``decoupage.json`` de la chaîne : ``split`` = train / entrainement ou val / validation (défaut) ;
    * splits/<split>.json : liste d'identifiants, liste d'objets, ou {"doc_ids": [...]}.
    """
    data = load_json(path)
    if isinstance(data, dict) and "plis" in data:
        cle = SPLITS_DECOUPAGE.get(split or "val", split or "validation")
        if "test" in cle:
            raise ValueError("le test scellé n'est pas lu ici")
        return list(data[cle])
    if isinstance(data, dict):
        data = data.get("doc_ids") or data.get("documents") or []
    return [d["doc_id"] if isinstance(d, dict) else str(d) for d in data]


def find_image(images_dir: str | Path, doc_id: str) -> Path | None:
    """<doc_id>.<ext>, ou la page 1 au nommage de la chaîne (<doc_id>_p1.<ext>)."""
    images_dir = Path(images_dir)
    for nom in (doc_id, f"{doc_id}_p1"):
        for ext in IMAGE_EXTS:
            for cand in (images_dir / f"{nom}{ext}", images_dir / f"{nom}{ext.upper()}"):
                if cand.exists():
                    return cand
    return None


def doc_id_du_fichier(chemin: str | Path) -> str | None:
    """Identifiant MNM-XXXXXX lu dans un nom de fichier (``MNM-000012_p1.png``), sinon None."""
    return doc_id_depuis_nom(Path(chemin).name)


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
