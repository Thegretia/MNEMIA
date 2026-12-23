"""Repli documenté du détecteur (cahier des charges v5.0, §7.5) : gabarits + régression légère.

Déclenché si la mAP@0,5 de validation de YOLOv8n est < 0,20 le jeudi 17 décembre à midi.
1. Gabarits : k-moyennes sur les boîtes normalisées des pages d'entraînement (4 classes x [cx,cy,w,h]).
2. Descripteurs : MobileNetV3-Small (ImageNet) sur la page en 224 px, vecteur de 576 valeurs.
3. Régression : un classifieur choisit le gabarit, une régression ridge corrige ses coordonnées,
   et une régression logistique par classe estime la présence de la zone.

    python regression_zones.py train --annotations A.json --split-train train.json --images-dir P --out repli.pkl
    python regression_zones.py predict --model repli.pkl --images-dir P --split val.json --out pred_repli_val.json
Le résultat a le même format que predict.py, avec methode_detection = "repli".
"""
from __future__ import annotations

import argparse
import hashlib
import pickle
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "yolo"))
from common import CLASSES, doc_id_du_fichier, find_image, load_annotations, load_split_ids, save_json  # noqa: E402


class Descripteur:
    def __init__(self, pretrained: bool = True):
        import torch
        from torchvision.models import MobileNet_V3_Small_Weights, mobilenet_v3_small

        w = MobileNet_V3_Small_Weights.IMAGENET1K_V1 if pretrained else None
        net = mobilenet_v3_small(weights=w)
        net.classifier = torch.nn.Identity()
        self.net = net.eval()
        self.torch = torch

    def __call__(self, path: Path) -> np.ndarray:
        t = self.torch
        im = Image.open(path).convert("RGB").resize((224, 224))
        x = t.tensor(np.asarray(im), dtype=t.float32).permute(2, 0, 1)[None] / 255.0
        x = (x - t.tensor([0.485, 0.456, 0.406])[:, None, None]) / t.tensor([0.229, 0.224, 0.225])[:, None, None]
        with t.no_grad():
            return self.net(x)[0].numpy()


def cible(entry: dict, W: int, H: int):
    """Vecteur 16 valeurs (cx,cy,w,h normalisés x 4 classes) et masque de présence."""
    v, m = np.zeros(16), np.zeros(4, dtype=bool)
    for b in entry.get("boites", []):
        if b["label"] in CLASSES:
            k = CLASSES.index(b["label"])
            x, y, w, h = b["bbox"]
            v[4 * k:4 * k + 4] = [(x + w / 2) / W, (y + h / 2) / H, w / W, h / H]
            m[k] = True
    return v, m


def train(a) -> None:
    from sklearn.cluster import KMeans
    from sklearn.linear_model import LogisticRegression, Ridge

    ann = load_annotations(a.annotations)
    desc = Descripteur(pretrained=not a.no_pretrained)
    X, Y, M = [], [], []
    for doc_id in load_split_ids(a.split_train):
        if doc_id not in ann or (p := find_image(a.images_dir, doc_id)) is None:
            continue
        e = ann[doc_id]
        with Image.open(p) as im:
            W, H = im.size
        W, H = e.get("largeur") or W, e.get("hauteur") or H
        v, m = cible(e, W, H)
        X.append(desc(p)); Y.append(v); M.append(m)
    X, Y, M = np.array(X), np.array(Y), np.array(M)
    # classe absente : on la remplace par sa moyenne pour que les k-moyennes restent stables
    moy = np.array([Y[M[:, k], 4 * k:4 * k + 4].mean(0) if M[:, k].any() else np.zeros(4) for k in range(4)])
    Yf = Y.copy()
    for k in range(4):
        Yf[~M[:, k], 4 * k:4 * k + 4] = moy[k]
    k = min(a.k, len(X))
    km = KMeans(n_clusters=k, n_init=10, random_state=a.seed).fit(Yf)
    clf = LogisticRegression(max_iter=2000).fit(X, km.labels_) if k > 1 else None
    reg = Ridge(alpha=a.alpha).fit(X, Yf - km.cluster_centers_[km.labels_])
    pres = [LogisticRegression(max_iter=2000).fit(X, M[:, c]) if 0 < M[:, c].sum() < len(M) else bool(M[:, c].all())
            for c in range(4)]
    with open(a.out, "wb") as f:
        pickle.dump({"km": km, "clf": clf, "reg": reg, "pres": pres, "pretrained": not a.no_pretrained}, f)
    _empreinte(a.out).write_text(_sha256(a.out) + "\n", encoding="utf-8")
    print(f"Repli entraîné sur {len(X)} pages, {k} gabarits -> {a.out}")


def _sha256(chemin: Path) -> str:
    return hashlib.sha256(chemin.read_bytes()).hexdigest()


def _empreinte(modele: Path) -> Path:
    return modele.with_name(modele.name + ".sha256")


def charger_modele(chemin: Path) -> dict:
    """Un pickle exécute du code à l'ouverture : on vérifie d'abord l'empreinte écrite à l'entraînement."""
    fichier = _empreinte(chemin)
    if not fichier.is_file():
        raise SystemExit(f"Refusé : empreinte {fichier.name} absente, modèle non vérifiable.")
    if _sha256(chemin) != fichier.read_text(encoding="utf-8").strip():
        raise SystemExit(f"Refusé : {chemin.name} ne correspond pas à son empreinte.")
    with open(chemin, "rb") as f:
        return pickle.load(f)


def predict(a) -> None:
    mdl = charger_modele(a.model)
    desc = Descripteur(pretrained=mdl["pretrained"])
    ids = load_split_ids(a.split) if a.split else [doc_id_du_fichier(p) or p.stem for p in sorted(a.images_dir.iterdir())]
    out = []
    for doc_id in ids:
        p = find_image(a.images_dir, doc_id)
        if p is None:
            continue
        with Image.open(p) as im:
            W, H = im.size
        x = desc(p)[None]
        if mdl["clf"] is not None:
            proba = mdl["clf"].predict_proba(x)[0]
            g, conf_g = mdl["clf"].classes_[proba.argmax()], float(proba.max())
        else:
            g, conf_g = 0, 1.0
        v = mdl["km"].cluster_centers_[g] + mdl["reg"].predict(x)[0]
        boites = []
        for c, label in enumerate(CLASSES):
            pc = mdl["pres"][c]
            p_pres = float(pc.predict_proba(x)[0, 1]) if hasattr(pc, "predict_proba") else float(pc)
            if p_pres < 0.5:
                continue
            cx, cy, w, h = np.clip(v[4 * c:4 * c + 4], 0, 1)
            boites.append({"label": label,
                           "bbox": [int((cx - w / 2) * W), int((cy - h / 2) * H), int(w * W), int(h * H)],
                           "score": round(p_pres * conf_g, 4)})
        out.append({"doc_id": doc_id, "boites": boites, "methode_detection": "repli",
                    "versions": {"detecteur": a.version}})
    save_json(out, a.out)
    print(f"{len(out)} pages -> {a.out}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--annotations", type=Path, required=True)
    t.add_argument("--split-train", type=Path, required=True)
    t.add_argument("--images-dir", type=Path, required=True)
    t.add_argument("--out", type=Path, required=True)
    t.add_argument("--k", type=int, default=8, help="nombre de gabarits")
    t.add_argument("--alpha", type=float, default=10.0, help="régularisation ridge")
    t.add_argument("--seed", type=int, default=42)
    t.add_argument("--no-pretrained", action="store_true", help="sans poids ImageNet (tests hors ligne)")
    q = sub.add_parser("predict")
    q.add_argument("--model", type=Path, required=True)
    q.add_argument("--images-dir", type=Path, required=True)
    q.add_argument("--split", type=Path)
    q.add_argument("--version", default="repli-v0.1")
    q.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    train(a) if a.cmd == "train" else predict(a)


if __name__ == "__main__":
    main()
