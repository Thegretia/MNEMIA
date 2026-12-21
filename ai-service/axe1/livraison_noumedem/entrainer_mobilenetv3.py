#!/usr/bin/env python3
"""Jour 2 - NOU MEDEM Nerge : MobileNetV3 (branche image) - entrainement, choix du checkpoint, inference -> score_cnn.json

Regles : entrainement sur 'train', selection du checkpoint sur 'validation'. Le split 'test' (scelle) n'est JAMAIS charge
(sauf --autoriser-test, reserve au jour 5 avec validation du responsable technique).

Usage :
  python entrainer_mobilenetv3.py --manifest documents.json --covers covers/ --out sortie/ --epochs 12 --pretrained
"""
import argparse, json, random
from pathlib import Path
import numpy as np, torch, torch.nn as nn
from PIL import Image
from torch.utils.data import Dataset, DataLoader
from torchvision import models, transforms as T

POS = "memoire"  # classe positive (index 1) ; "autre" = 0

class Covers(Dataset):
    def __init__(self, docs, covers, tf):
        self.docs, self.covers, self.tf = docs, Path(covers), tf
    def __len__(self): return len(self.docs)
    def __getitem__(self, i):
        d = self.docs[i]
        img = Image.open(self.covers / f"{d['doc_id']}.png").convert("RGB")
        return self.tf(img), int(d["label"] == POS), d["doc_id"]

def seed_all(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)

def evaluate(model, dl, dev):
    model.eval(); ids, ys, ps = [], [], []
    with torch.no_grad():
        for x, y, i in dl:
            p = torch.softmax(model(x.to(dev)), 1)[:, 1].cpu().numpy()
            ps += p.tolist(); ys += y.tolist(); ids += list(i)
    return ids, np.array(ys), np.array(ps)

def metrics(y, p, thr=0.5):
    pr = (p >= thr).astype(int)
    tp = int(((pr == 1) & (y == 1)).sum()); fp = int(((pr == 1) & (y == 0)).sum()); fn = int(((pr == 0) & (y == 1)).sum()); tn = int(((pr == 0) & (y == 0)).sum())
    rec = tp / max(tp + fn, 1); prec = tp / max(tp + fp, 1)
    f2 = 5 * prec * rec / max(4 * prec + rec, 1e-9)
    return dict(recall=rec, precision=prec, f2=f2, tp=tp, fp=fp, fn=fn, tn=tn)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True); ap.add_argument("--covers", required=True); ap.add_argument("--out", default="sortie")
    ap.add_argument("--epochs", type=int, default=12); ap.add_argument("--bs", type=int, default=16); ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--size", type=int, default=224); ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--pretrained", action="store_true"); ap.add_argument("--autoriser-test", action="store_true")
    ap.add_argument("--infer-only", help="checkpoint .pt : inference seule")
    a = ap.parse_args(); seed_all(a.seed)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    docs = json.loads(Path(a.manifest).read_text(encoding="utf-8"))
    by = lambda s: [d for d in docs if d["split"] == s]
    norm = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    tf_tr = T.Compose([T.Resize((a.size, a.size)), T.RandomAffine(2, translate=(0.02, 0.02), scale=(0.97, 1.03), fill=255), T.ColorJitter(0.2, 0.2), T.ToTensor(), norm])
    tf_ev = T.Compose([T.Resize((a.size, a.size)), T.ToTensor(), norm])
    model = models.mobilenet_v3_small(weights="DEFAULT" if a.pretrained else None)
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, 2); model.to(dev)

    if not a.infer_only:
        tr, va = by("train"), by("validation")
        assert tr and va, "splits train/validation vides"
        dl_tr = DataLoader(Covers(tr, a.covers, tf_tr), a.bs, shuffle=True)
        dl_va = DataLoader(Covers(va, a.covers, tf_ev), a.bs)
        npos = sum(d["label"] == POS for d in tr); w = torch.tensor([1.0, (len(tr) - npos) / max(npos, 1)], dtype=torch.float32).to(dev)
        crit = nn.CrossEntropyLoss(weight=w); opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
        sch = torch.optim.lr_scheduler.CosineAnnealingLR(opt, a.epochs)
        best, hist = -1, []
        for ep in range(a.epochs):
            model.train(); tot = 0
            for x, y, _ in dl_tr:
                opt.zero_grad(); l = crit(model(x.to(dev)), y.to(dev)); l.backward(); opt.step(); tot += l.item() * len(y)
            sch.step()
            _, yv, pv = evaluate(model, dl_va, dev); m = metrics(yv, pv)
            hist.append({"epoch": ep + 1, "loss": tot / len(tr), **m}); print(hist[-1])
            if m["f2"] > best:  # critere : F2 validation (favorise le rappel, objectif O1)
                best = m["f2"]; torch.save(model.state_dict(), out / "mobilenetv3_best.pt")
        (out / "historique_entrainement.json").write_text(json.dumps(hist, indent=2))
        (out / "config_entrainement.json").write_text(json.dumps(vars(a) | {"device": dev, "critere_checkpoint": "F2 validation"}, indent=2))
    ck = a.infer_only or out / "mobilenetv3_best.pt"
    model.load_state_dict(torch.load(ck, map_location=dev))
    splits = ["train", "validation"] + (["test"] if a.autoriser_test else [])
    scores = {}
    for s in splits:
        if not by(s): continue
        ids, y, p = evaluate(model, DataLoader(Covers(by(s), a.covers, tf_ev), a.bs), dev)
        scores.update({i: round(float(v), 6) for i, v in zip(ids, p)})
        if s == "validation": (out / "rapport_validation_cnn.json").write_text(json.dumps(metrics(y, p), indent=2))
    (out / "score_cnn.json").write_text(json.dumps(scores, indent=2))
    print(f"score_cnn.json : {len(scores)} doc_id (test {'inclus' if a.autoriser_test else 'EXCLU - scelle'})")

if __name__ == "__main__":
    main()
