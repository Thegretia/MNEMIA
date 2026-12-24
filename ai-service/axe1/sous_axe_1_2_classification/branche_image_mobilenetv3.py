"""Branche image de la classification (Axe 1 · sous-axe 1.2) : MobileNetV3-Large + tête binaire.

score_cnn = P(« memoire ») entre 0 et 1, pour UNE page (la page de garde).
Le backbone pré-entraîné (ImageNet) est gelé ; seule la dernière couche est entraînée.

Fonctions principales
  rows_from_corpus()                           corpus de la chaîne : identifiants MNM-XXXXXX, découpage de l'équipe
  load_rows / audit_rows / provisional_split   préparer les données (index CSV)
  train(...)                                   entraîner, choisir le checkpoint sur la VALIDATION
  cross_validate(...)                          protocole de la chaîne : 5 plis x 3 graines, nombre d'époques FIXE,
                                               probabilités hors pli au format de probabilites_hors_pli.json
  image_predict(path)                          score_cnn d'une image (CPU), None si illisible
  predict_batch / predict_dataset              scores par lot / par doc_id

Réglage retenu sur la validation par NOUMEDEM (18/12) : page en portrait 320 x 224, pas d'augmentation,
deux derniers blocs dégelés, lr 3e-4 (« portrait_degel2 »). Il est exposé sous REGLAGE_PORTRAIT_DEGEL2.

Règles du projet : jamais de split fait ici (sauf provisoire), jamais d'accès au test scellé.

Usage (depuis ai-service/axe1, MNEMIA_AXE1_DONNEES défini) :
  python -m sous_axe_1_2_classification.branche_image_mobilenetv3 train --corpus --portrait --unfreeze-last 2 \
      --lr 3e-4 --epochs 30 --no-augment --out <dossier privé>
  python -m sous_axe_1_2_classification.branche_image_mobilenetv3 cv --portrait --unfreeze-last 2 --lr 3e-4 \
      --epochs 21 --no-augment --out <dossier privé>
"""
import argparse, csv, datetime, hashlib, json, logging, os, platform, random, sys, time
from pathlib import Path
from typing import List, Optional

import numpy as np
import torch
import torch.nn as nn
from PIL import Image
from torchvision import models, transforms

log = logging.getLogger("image_branch")
IMG_SIZE = 224
IMG_PORTRAIT = (320, 224)  # hauteur, largeur
GRAINES_CHAINE = (11, 22, 33)  # mêmes graines que experiences.py
NOM_CHAINE = "mobilenetv3_large_imagenet"
REGLAGE_PORTRAIT_DEGEL2 = {"img_size": IMG_PORTRAIT, "unfreeze_last": 2, "lr": 3e-4, "augment": False}
MEAN, STD = [0.485, 0.456, 0.406], [0.229, 0.224, 0.225]  # normalisation ImageNet
CLASSES = ["autre", "memoire"]  # indice 0 = autre, 1 = memoire ; score = P(memoire)
DEFAULT_WEIGHTS_DIR = Path(os.environ.get("MNEMIA_CNN_DIR", Path(__file__).parent / "weights" / "mobilenetv3_cnn"))
WEIGHTS_FILE, CONFIG_FILE = "mobilenetv3_cnn.pt", "config.json"


# ------------------------------------------------------------------ outils
def set_seed(seed: int):
    random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)


def build_model(pretrained: bool = True, unfreeze_last: int = 0) -> nn.Module:
    """MobileNetV3-Large, backbone gelé, une seule sortie (logit « memoire »).
    unfreeze_last = n dégèle les n derniers blocs de `features` (à n'utiliser que si la validation le justifie)."""
    weights = models.MobileNet_V3_Large_Weights.DEFAULT if pretrained else None
    model = models.mobilenet_v3_large(weights=weights)
    for p in model.parameters():
        p.requires_grad = False
    model.classifier[3] = nn.Linear(model.classifier[3].in_features, 1)
    for blk in list(model.features)[len(model.features) - unfreeze_last:] if unfreeze_last > 0 else []:
        for p in blk.parameters():
            p.requires_grad = True
    return model


class _AddNoise:
    def __init__(self, std=0.02, p=0.5): self.std, self.p = std, p
    def __call__(self, t):
        return (t + torch.randn_like(t) * self.std).clamp(0, 1) if random.random() < self.p else t


def _hw(size):
    """224 -> (224, 224) ; (320, 224) ou [320, 224] -> (320, 224) (hauteur, largeur)."""
    return (int(size), int(size)) if isinstance(size, (int, float)) else (int(size[0]), int(size[1]))


def make_transforms(train: bool, size=IMG_SIZE, mean=MEAN, std=STD, augment: bool = True):
    """Même prétraitement partout. L'augmentation n'existe qu'à l'entraînement :
    les vrais scans sont penchés, sombres, flous ou bruités. ``size`` : entier (carré) ou (hauteur, largeur)."""
    norm = transforms.Normalize(mean=mean, std=std)
    size = _hw(size)
    if not train or not augment:
        return transforms.Compose([transforms.Resize(size), transforms.ToTensor(), norm])
    return transforms.Compose([
        transforms.RandomRotation(4, fill=(255, 255, 255)),
        transforms.ColorJitter(brightness=0.3, contrast=0.3),
        transforms.RandomApply([transforms.GaussianBlur(3, sigma=(0.1, 1.2))], p=0.3),
        transforms.Resize(size), transforms.ToTensor(), _AddNoise(), norm])


# ------------------------------------------------------------------ données
def rows_from_corpus(config=None):
    """(train_rows, val_rows) depuis le corpus de la chaîne : pli 0 = validation, plis 1 à 4 = entraînement.
    Chaque ligne : doc_id (MNM-XXXXXX), label, path (page 1), pli. Le test scellé n'est jamais lu."""
    from commun.corpus import charger_corpus, du_split

    docs = charger_corpus(config)
    rows = {d.doc_id: {"doc_id": d.doc_id, "label": d.label, "path": str(d.page1), "pli": d.pli} for d in docs}
    return ([rows[d.doc_id] for d in du_split(docs, "entrainement")],
            [rows[d.doc_id] for d in du_split(docs, "validation")])


def load_rows(index_csvs) -> List[dict]:
    """Lit un ou plusieurs index.csv (colonnes doc_id, label, image). Le chemin image est relatif au CSV."""
    if isinstance(index_csvs, (str, Path)):
        index_csvs = [index_csvs]
    rows = []
    for ic in index_csvs:
        base = Path(ic).parent
        with open(ic, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r["label"] not in CLASSES:
                    raise ValueError(f"{r['doc_id']}: label inconnu {r['label']!r} (attendu {CLASSES})")
                rows.append({"doc_id": r["doc_id"], "label": r["label"], "path": str(base / r["image"])})
    ids = [r["doc_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("doc_id en double entre les index")
    return rows


def audit_rows(rows) -> dict:
    """Ouvre chaque image : illisibles, tailles inhabituelles, doublons exacts (SHA-1)."""
    bad, sizes, seen, dups = [], {}, {}, []
    for r in rows:
        try:
            with Image.open(r["path"]) as im:
                im.load(); sizes[im.size] = sizes.get(im.size, 0) + 1
            h = hashlib.sha1(Path(r["path"]).read_bytes()).hexdigest()
            if h in seen: dups.append((r["doc_id"], seen[h]))
            seen.setdefault(h, r["doc_id"])
        except Exception as e:
            bad.append((r["doc_id"], repr(e)))
    return {"illisibles": bad, "doublons": dups, "tailles": sizes,
            "par_classe": {c: sum(r["label"] == c for r in rows) for c in CLASSES}}


def read_split_ids(path) -> set:
    """doc_id d'un split fourni par Dassi : liste .txt (un doc_id par ligne : train.txt, validation.txt)
    ou .csv (colonne doc_id). Refuse le test scellé (tout nom contenant « test »)."""
    path = Path(path)
    if "test" in path.name.lower():
        raise ValueError("Le test scellé ne s'ouvre pas avant le 20/12 (recette finale, avec le responsable).")
    if path.suffix.lower() == ".csv":
        with open(path, encoding="utf-8-sig") as f:
            return {r["doc_id"].strip() for r in csv.DictReader(f) if r.get("doc_id", "").strip()}
    lines = [l.strip() for l in path.read_text(encoding="utf-8-sig").splitlines()]
    return {l for l in lines if l and not l.startswith("#") and l.lower() != "doc_id"}


def provisional_split(rows, val_frac=0.2, seed=42):
    """Split PROVISOIRE par document, stratifié par classe. À remplacer par ceux de Dassi. Pas de test."""
    rng = random.Random(seed)
    tr, va = [], []
    for c in CLASSES:
        sub = sorted((r for r in rows if r["label"] == c), key=lambda r: r["doc_id"])
        rng.shuffle(sub)
        k = max(1, int(round(len(sub) * val_frac))) if len(sub) > 1 else 0
        va += sub[:k]; tr += sub[k:]
    return tr, va


class DocImageDataset(torch.utils.data.Dataset):
    def __init__(self, rows, transform):
        self.rows, self.tf = rows, transform
    def __len__(self): return len(self.rows)
    def __getitem__(self, i):
        r = self.rows[i]
        with Image.open(r["path"]) as im:
            x = self.tf(im.convert("RGB"))
        return x, torch.tensor(float(r["label"] == "memoire")), r["doc_id"]


# ------------------------------------------------------------------ métriques
def binary_metrics(y, s, thr=0.5) -> dict:
    y, s = np.asarray(y).astype(int), np.asarray(s, dtype=float)
    p = (s >= thr).astype(int)
    tp, fp, fn, tn = int(((p == 1) & (y == 1)).sum()), int(((p == 1) & (y == 0)).sum()), int(((p == 0) & (y == 1)).sum()), int(((p == 0) & (y == 0)).sum())
    rec = tp / (tp + fn) if tp + fn else 0.0
    pre = tp / (tp + fp) if tp + fp else 0.0
    f1 = 2 * pre * rec / (pre + rec) if pre + rec else 0.0
    return {"threshold": float(thr), "recall": rec, "precision": pre, "f1": f1, "tp": tp, "fp": fp, "fn": fn, "tn": tn}


def auc_score(y, s) -> float:
    y, s = np.asarray(y).astype(int), np.asarray(s, dtype=float)
    npos, nneg = int((y == 1).sum()), int((y == 0).sum())
    if npos == 0 or nneg == 0:
        return float("nan")
    _, inv, cnt = np.unique(s, return_inverse=True, return_counts=True)
    ranks = (np.cumsum(cnt) - (cnt - 1) / 2.0)[inv]  # rangs moyens (égalités)
    return float((ranks[y == 1].sum() - npos * (npos + 1) / 2) / (npos * nneg))


def choose_threshold(y, s, target_recall=0.90):
    """Plus haut seuil de VALIDATION qui garde un rappel >= cible (donc la meilleure précision possible)."""
    s = np.asarray(s, dtype=float)
    best = None
    for t in sorted(set(np.round(s, 6).tolist()) | {0.5}):
        if 0.0 < t < 1.0 and binary_metrics(y, s, t)["recall"] >= target_recall:
            best = t
    if best is None:  # cible inatteignable : on prend le seuil au rappel maximal
        best = max(min(float(s.min()), 0.5), 1e-6)
        return best, False
    return float(best), True


# ------------------------------------------------------------------ entraînement
def _predict_loader(model, loader, device, loss_fn=None):
    model.eval()
    ys, ss, ids, tot, n = [], [], [], 0.0, 0
    with torch.inference_mode():
        for x, y, did in loader:
            logit = model(x.to(device)).squeeze(1)
            if loss_fn is not None:
                tot += float(loss_fn(logit, y.to(device))) * len(y); n += len(y)
            ys += y.tolist(); ss += torch.sigmoid(logit).cpu().tolist(); ids += list(did)
    return np.array(ys), np.array(ss), ids, (tot / n if n else float("nan"))


def selection_key(m05, val_loss, min_precision=0.7):
    """Ordre de choix du checkpoint. Garde-fou : un modèle qui répond « memoire » à tout a un rappel de 1,0 ;
    on ne retient donc que les époques de précision >= min_precision, puis le MEILLEUR RAPPEL, puis la précision, puis la perte."""
    return (m05["precision"] >= min_precision, round(m05["recall"], 6), round(m05["precision"], 6), -val_loss)


def selection_key_auc(auc, val_loss):
    """Choix du checkpoint indépendant du seuil : meilleure AUC de validation, puis plus petite perte.
    Un modèle qui répond « memoire » à tout a une AUC de 0,5 : il ne peut plus gagner, quelle que soit
    la précision atteinte (sur le corpus MNEMIA, aucune époque n'atteint la précision 0,7 de l'ancienne règle).
    Le seuil se choisit ensuite sur cette même validation (choose_threshold, rappel cible)."""
    a = -1.0 if auc is None or auc != auc else round(float(auc), 4)
    return (a, -val_loss)


def _fingerprint(rows):
    return hashlib.sha256("\n".join(sorted(r["doc_id"] for r in rows)).encode()).hexdigest()[:16]


def train(train_rows, val_rows, out_dir, epochs=12, batch_size=16, lr=1e-3, seed=42, pretrained=True,
          unfreeze_last=0, target_recall=0.90, min_precision=0.7, selection="auc", num_workers=0, device=None, split_source="inconnu", log_fn=print,
          img_size=IMG_SIZE, augment=True) -> dict:
    """Entraîne la tête, garde le checkpoint au MEILLEUR RAPPEL de validation
    (égalité : meilleure précision, puis plus petite perte). Écrit poids, config.json, courbes, scores de validation."""
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    set_seed(seed)
    device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
    n_pos = sum(r["label"] == "memoire" for r in train_rows); n_neg = len(train_rows) - n_pos
    if n_pos == 0 or n_neg == 0:
        raise ValueError(f"Il faut les deux classes dans train (memoire={n_pos}, autre={n_neg}).")
    if not val_rows:
        raise ValueError("Validation vide.")
    gen = torch.Generator().manual_seed(seed)
    tl = torch.utils.data.DataLoader(DocImageDataset(train_rows, make_transforms(True, img_size, augment=augment)), batch_size=batch_size,
                                     shuffle=True, generator=gen, num_workers=num_workers)
    vl = torch.utils.data.DataLoader(DocImageDataset(val_rows, make_transforms(False, img_size)), batch_size=batch_size, num_workers=num_workers)
    model = build_model(pretrained, unfreeze_last).to(device)
    pos_weight = torch.tensor([n_neg / n_pos], device=device)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=pos_weight)
    opt = torch.optim.Adam([p for p in model.parameters() if p.requires_grad], lr=lr)
    n_tot = sum(p.numel() for p in model.parameters()); n_trn = sum(p.numel() for p in model.parameters() if p.requires_grad)
    log_fn(f"Paramètres : {n_tot:,} au total, {n_trn:,} entraînables | train {len(train_rows)} (memoire={n_pos}, autre={n_neg}) | val {len(val_rows)} | {device}")

    hist, best, best_key = [], None, None
    for ep in range(1, epochs + 1):
        model.train()
        for m in model.modules():  # backbone gelé : on fige aussi les statistiques BatchNorm
            if isinstance(m, nn.BatchNorm2d): m.eval()
        t0, tot, n = time.time(), 0.0, 0
        for x, y, _ in tl:
            x, y = x.to(device), y.to(device)
            opt.zero_grad()
            loss = loss_fn(model(x).squeeze(1), y)
            loss.backward(); opt.step()
            tot += float(loss.detach()) * len(y); n += len(y)
        y_v, s_v, _, vloss = _predict_loader(model, vl, device, loss_fn)
        m05 = binary_metrics(y_v, s_v, 0.5)
        row = {"epoch": ep, "train_loss": tot / n, "val_loss": vloss, "val_recall": m05["recall"],
               "val_precision": m05["precision"], "val_f1": m05["f1"], "val_auc": auc_score(y_v, s_v), "seconds": round(time.time() - t0, 1)}
        hist.append(row)
        log_fn("ép {epoch:02d} | perte train {train_loss:.4f} val {val_loss:.4f} | rappel {val_recall:.3f} précision {val_precision:.3f} AUC {val_auc:.3f} | {seconds}s".format(**row))
        key = selection_key_auc(row["val_auc"], vloss) if selection == "auc" else selection_key(m05, vloss, min_precision)
        if best_key is None or key > best_key:
            best_key, best = key, ep
            torch.save(model.state_dict(), out / WEIGHTS_FILE)
    with open(out / "curves.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(hist[0])); w.writeheader(); w.writerows(hist)
    try:
        import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(1, 2, figsize=(10, 3.6)); e = [h["epoch"] for h in hist]
        ax[0].plot(e, [h["train_loss"] for h in hist], label="train"); ax[0].plot(e, [h["val_loss"] for h in hist], label="validation")
        ax[0].set_title("Perte"); ax[0].set_xlabel("époque"); ax[0].legend()
        ax[1].plot(e, [h["val_recall"] for h in hist], label="rappel"); ax[1].plot(e, [h["val_precision"] for h in hist], label="précision")
        ax[1].axvline(best, ls="--", c="gray"); ax[1].set_title("Validation (seuil 0,5)"); ax[1].set_xlabel("époque"); ax[1].legend()
        fig.tight_layout(); fig.savefig(out / "curves.png", dpi=120); plt.close(fig)
    except Exception as e:  # matplotlib facultatif
        log_fn(f"(courbes non tracées : {e})")

    model.load_state_dict(torch.load(out / WEIGHTS_FILE, map_location=device, weights_only=True))  # meilleur checkpoint
    y_v, s_v, ids_v, _ = _predict_loader(model, vl, device)
    thr, reached = choose_threshold(y_v, s_v, target_recall)
    with open(out / "scores_val.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["doc_id", "label", "score_cnn"])
        for d, y, s in zip(ids_v, y_v, s_v): w.writerow([d, CLASSES[int(y)], f"{s:.6f}"])
    cfg = {
        "architecture": "mobilenet_v3_large", "init_weights": "torchvision MobileNet_V3_Large_Weights.DEFAULT (ImageNet)" if pretrained else "aléatoire (test)",
        "head": "classifier[3] = Linear(1280, 1)", "unfreeze_last_blocks": unfreeze_last,
        "img_size": list(_hw(img_size)), "augmentation": bool(augment), "mean": MEAN, "std": STD, "classes": CLASSES, "positive_class": "memoire",
        "score": "sigmoid(logit) = P(memoire)", "seed": seed, "epochs": epochs, "batch_size": batch_size, "lr": lr,
        "pos_weight": float(pos_weight), "best_epoch": best, "selection_rule": ("meilleure AUC de validation, puis plus petite perte" if selection == "auc" else f"précision val >= {min_precision}, puis meilleur rappel val, puis précision, puis perte"), "selection": selection, "min_precision": min_precision,
        "threshold_val": thr, "threshold_target_recall": target_recall, "threshold_target_reached": reached,
        "metrics_val_at_0.5": binary_metrics(y_v, s_v, 0.5), "metrics_val_at_threshold": binary_metrics(y_v, s_v, thr), "auc_val": auc_score(y_v, s_v),
        "n_train": len(train_rows), "n_val": len(val_rows), "train_fingerprint": _fingerprint(train_rows), "val_fingerprint": _fingerprint(val_rows),
        "split_source": split_source, "test_scelle_utilise": False,
        "python": sys.version.split()[0], "torch": torch.__version__, "torchvision": __import__("torchvision").__version__,
        "platform": platform.platform(), "device": str(device), "date": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    (out / CONFIG_FILE).write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    _MODEL_CACHE.clear()
    log_fn(f"Meilleure époque : {best} | rappel val @0,5 = {cfg['metrics_val_at_0.5']['recall']:.3f} | seuil val = {thr:.3f} (cible atteinte : {reached})")
    return cfg


# ------------------------------------------------------------------ protocole de la chaîne (validation croisée)
class _PartieEntrainable(nn.Module):
    """Blocs dégelés + tête : ce qui s'entraîne au-dessus des sorties (figées) du tronc gelé."""

    def __init__(self, model: nn.Module, unfreeze_last: int):
        super().__init__()
        n = len(model.features)
        self.blocs = nn.Sequential(*list(model.features)[n - unfreeze_last:]) if unfreeze_last > 0 else nn.Identity()
        self.pool, self.classifier = model.avgpool, model.classifier

    def forward(self, x):
        return self.classifier(torch.flatten(self.pool(self.blocs(x)), 1))


def _tronc(model: nn.Module, unfreeze_last: int) -> nn.Module:
    n = len(model.features)
    return nn.Sequential(*list(model.features)[: n - unfreeze_last]) if unfreeze_last > 0 else model.features


def trunk_features(rows, img_size, unfreeze_last, pretrained=True, batch_size=16, device="cpu") -> torch.Tensor:
    """Sorties du tronc gelé (BatchNorm en évaluation) pour chaque page, calculées une seule fois.
    Exact sans augmentation : le tronc ne change pas d'un pli ou d'une graine à l'autre."""
    model = build_model(pretrained, unfreeze_last).to(device).eval()
    tronc = _tronc(model, unfreeze_last)
    loader = torch.utils.data.DataLoader(DocImageDataset(rows, make_transforms(False, img_size)), batch_size=batch_size)
    sorties = []
    with torch.inference_mode():
        for x, _, _ in loader:
            sorties.append(tronc(x.to(device)).cpu())
    return torch.cat(sorties)


def _entrainer_tete(feats, y, base_state, unfreeze_last, epochs, lr, seed, batch_size, pretrained):
    set_seed(seed)
    model = build_model(False, unfreeze_last)
    if pretrained:
        model.load_state_dict(base_state, strict=False)  # tronc et blocs : ImageNet ; tête : tirée par la graine
    partie = _PartieEntrainable(model, unfreeze_last)
    for m in partie.modules():
        if isinstance(m, nn.BatchNorm2d):
            m.eval()
    n_pos = float(y.sum()); n_neg = float(len(y) - n_pos)
    loss_fn = nn.BCEWithLogitsLoss(pos_weight=torch.tensor([n_neg / n_pos]))
    opt = torch.optim.Adam([p for p in partie.parameters() if p.requires_grad], lr=lr)
    gen = torch.Generator().manual_seed(seed)
    for _ in range(epochs):
        partie.train()
        for m in partie.modules():
            if isinstance(m, nn.BatchNorm2d):
                m.eval()
        ordre = torch.randperm(len(y), generator=gen)
        for k in range(0, len(y), batch_size):
            idx = ordre[k:k + batch_size]
            opt.zero_grad()
            loss = loss_fn(partie(feats[idx]).squeeze(1), y[idx])
            loss.backward(); opt.step()
    return partie.eval()


def cross_validate(rows, out_dir, epochs=21, seeds=GRAINES_CHAINE, img_size=IMG_PORTRAIT, unfreeze_last=2, lr=3e-4,
                   batch_size=16, pretrained=True, augment=False, log_fn=print) -> dict:
    """Protocole de la chaîne (experiences.py) : chaque pli est prédit par un modèle entraîné sur les 4 autres,
    pour chaque graine, avec un nombre d'époques FIXÉ d'avance (aucun choix de checkpoint sur le pli évalué).
    ``rows`` porte la colonne ``pli``. Écrit hors_pli.json ({graine: {doc_id: score}}, format de
    probabilites_hors_pli.json) et metriques.json (AUC par graine, tous plis et plis 1 à 4)."""
    if augment:
        raise ValueError("cross_validate suppose une entrée sans augmentation (tronc calculé une fois).")
    out = Path(out_dir); out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    feats = trunk_features(rows, img_size, unfreeze_last, pretrained)
    log_fn(f"tronc gelé : {tuple(feats.shape)} en {time.time() - t0:.0f} s")
    base_state = None
    if pretrained:  # tout sauf la tête finale, qui est tirée par la graine de chaque pli
        base_state = {k: v for k, v in build_model(True, unfreeze_last).state_dict().items() if not k.startswith("classifier.3.")}
    y = torch.tensor([float(r["label"] == "memoire") for r in rows])
    plis = np.array([int(r["pli"]) for r in rows])
    ids = [r["doc_id"] for r in rows]
    hors_pli, metriques = {}, {}
    for seed in seeds:
        scores = np.zeros(len(rows))
        for pli in sorted(set(plis.tolist())):
            tr, ev = np.where(plis != pli)[0], np.where(plis == pli)[0]
            partie = _entrainer_tete(feats[tr], y[tr], base_state, unfreeze_last, epochs, lr, seed + pli, batch_size, pretrained)
            with torch.inference_mode():
                scores[ev] = torch.sigmoid(partie(feats[ev]).squeeze(1)).numpy()
        yy = y.numpy()
        hors_pli[str(seed)] = {i: round(float(s), 6) for i, s in zip(ids, scores)}
        hors_0 = plis != 0
        metriques[str(seed)] = {"auc_tous_plis": auc_score(yy, scores), "auc_plis_1_4": auc_score(yy[hors_0], scores[hors_0]),
                                "auc_par_pli": {str(k): auc_score(yy[plis == k], scores[plis == k]) for k in sorted(set(plis.tolist()))}}
        log_fn(f"graine {seed} : AUC hors pli {metriques[str(seed)]['auc_tous_plis']:.3f} ({time.time() - t0:.0f} s)")
    aucs = [m["auc_tous_plis"] for m in metriques.values()]
    resume = {
        "modele": NOM_CHAINE, "protocole": "5 plis de decoupage.json x graines, époques fixes, aucun choix sur le pli évalué",
        "img_size": list(_hw(img_size)), "unfreeze_last": unfreeze_last, "lr": lr, "epochs": epochs, "augmentation": augment,
        "init_weights": "ImageNet (torchvision DEFAULT)" if pretrained else "aléatoire (test)",
        "n": len(rows), "graines": list(map(int, seeds)), "auc_moyenne": float(np.mean(aucs)), "auc_ecart_type": float(np.std(aucs)),
        "par_graine": metriques, "test_scelle_utilise": False, "secondes": round(time.time() - t0, 1),
        "torch": torch.__version__, "date": datetime.datetime.now().isoformat(timespec="seconds"),
    }
    (out / "hors_pli.json").write_text(json.dumps({NOM_CHAINE: hors_pli}, indent=1), encoding="utf-8")
    (out / "metriques.json").write_text(json.dumps(resume, indent=2, ensure_ascii=False), encoding="utf-8")
    return resume


# ------------------------------------------------------------------ inférence (CPU)
_MODEL_CACHE = {}


def load_model(weights_dir=None):
    wd = Path(weights_dir or DEFAULT_WEIGHTS_DIR)
    key = str(wd.resolve())
    if key not in _MODEL_CACHE:
        cfg = json.loads((wd / CONFIG_FILE).read_text(encoding="utf-8"))
        model = build_model(pretrained=False)
        model.load_state_dict(torch.load(wd / WEIGHTS_FILE, map_location="cpu", weights_only=True))
        model.eval()
        _MODEL_CACHE[key] = (model, make_transforms(False, cfg["img_size"], cfg["mean"], cfg["std"]), cfg)
    return _MODEL_CACHE[key]


def _open_rgb(src):
    if isinstance(src, Image.Image):
        return src.convert("RGB")
    with Image.open(src) as im:
        im.load()
        return im.convert("RGB")


def predict_batch(images, weights_dir=None, batch_size=16) -> List[Optional[float]]:
    """Scores pour une liste de chemins (ou images PIL). Une image illisible donne None sans arrêter le lot."""
    model, tf, _ = load_model(weights_dir)
    out: List[Optional[float]] = [None] * len(images)
    tensors, idx = [], []
    for i, src in enumerate(images):
        try:
            tensors.append(tf(_open_rgb(src))); idx.append(i)
        except Exception as e:
            log.warning("image illisible (%s) : %r", src, e)
    with torch.inference_mode():
        for k in range(0, len(tensors), batch_size):
            probs = torch.sigmoid(model(torch.stack(tensors[k:k + batch_size])).squeeze(1)).tolist()
            for j, p in zip(idx[k:k + batch_size], probs):
                out[j] = float(p)
    return out


def image_predict(path_image, weights_dir=None) -> Optional[float]:
    """score_cnn entre 0 et 1 (1 = probablement une page de garde de mémoire).
    Retourne None si l'image est absente ou corrompue (le wrapper de fusion gère la modalité manquante)."""
    return predict_batch([path_image], weights_dir)[0]


def predict_dataset(rows, out_csv, weights_dir=None, batch_size=16):
    """Écrit doc_id, score_cnn (vide si image illisible) : fichier d'entrée de la fusion."""
    scores = predict_batch([r["path"] for r in rows], weights_dir, batch_size)
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["doc_id", "score_cnn"])
        for r, s in zip(rows, scores): w.writerow([r["doc_id"], "" if s is None else f"{s:.6f}"])
    return scores


# ------------------------------------------------------------------ ligne de commande
def _main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--corpus", action="store_true", help="corpus de la chaîne (MNM-, decoupage.json) au lieu d'index CSV")
    t.add_argument("--index", action="append", help="index.csv (répétable : mémoires, autres)")
    t.add_argument("--train-ids", help="train.txt ou .csv"); t.add_argument("--val-ids", help="validation.txt ou .csv")
    t.add_argument("--provisional-split", action="store_true")
    t.add_argument("--out", default=str(DEFAULT_WEIGHTS_DIR)); t.add_argument("--epochs", type=int, default=12)
    t.add_argument("--batch-size", type=int, default=16); t.add_argument("--lr", type=float, default=1e-3)
    t.add_argument("--seed", type=int, default=42); t.add_argument("--unfreeze-last", type=int, default=0)
    t.add_argument("--no-pretrained", action="store_true")
    c = sub.add_parser("cv", help="protocole de la chaîne sur le corpus (5 plis x 3 graines, époques fixes)")
    c.add_argument("--out", required=True); c.add_argument("--epochs", type=int, default=21)
    c.add_argument("--lr", type=float, default=3e-4); c.add_argument("--unfreeze-last", type=int, default=2)
    c.add_argument("--no-pretrained", action="store_true")
    for sp in (t, c):
        sp.add_argument("--portrait", action="store_true", help="320 x 224 (hauteur x largeur) au lieu de 224 x 224")
        sp.add_argument("--no-augment", action="store_true")
    p = sub.add_parser("predict"); p.add_argument("image"); p.add_argument("--weights", default=None)
    a = ap.parse_args()
    if a.cmd == "predict":
        print(image_predict(a.image, a.weights)); return
    taille = IMG_PORTRAIT if a.portrait else IMG_SIZE
    if a.cmd == "cv":
        tr, va = rows_from_corpus()
        cross_validate(tr + va, a.out, a.epochs, img_size=taille, unfreeze_last=a.unfreeze_last, lr=a.lr,
                       pretrained=not a.no_pretrained, augment=not a.no_augment)
        return
    if a.corpus:
        tr, va = rows_from_corpus()
        train(tr, va, a.out, a.epochs, a.batch_size, a.lr, a.seed, not a.no_pretrained, a.unfreeze_last,
              split_source="decoupage.json (pli 0 = validation)", img_size=taille, augment=not a.no_augment)
        return
    if not a.index:
        ap.error("fournir --corpus ou --index")
    rows = load_rows(a.index)
    if a.provisional_split:
        tr, va = provisional_split(rows, seed=a.seed); src = "provisoire (par document)"
    else:
        if not (a.train_ids and a.val_ids): ap.error("fournir --train-ids et --val-ids, ou --provisional-split")
        ti, vi = read_split_ids(a.train_ids), read_split_ids(a.val_ids)
        if ti & vi: raise SystemExit(f"FUITE : {len(ti & vi)} doc_id à la fois dans train et validation")
        tr, va = [r for r in rows if r["doc_id"] in ti], [r for r in rows if r["doc_id"] in vi]; src = "fichiers de split fournis"
    train(tr, va, a.out, a.epochs, a.batch_size, a.lr, a.seed, not a.no_pretrained, a.unfreeze_last, split_source=src,
          img_size=taille, augment=not a.no_augment)


if __name__ == "__main__":
    _main()
