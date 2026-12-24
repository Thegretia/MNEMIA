"""Génère de fausses pages de garde (niveau N0) pour tester la chaîne 1.3 sans attendre 1.1.

Ce n'est PAS le générateur synthétique officiel (sous-axe 1.1, voir sous_axe_1_1_corpus/generateurs/scans_synthetiques/ et la branche nerge-couvertures-synthetiques) :
juste assez réaliste pour vérifier que conversion, entraînement, prédiction et mAP tournent.

    python make_toy_dataset.py --out /tmp/toy --n 60
Produit : <out>/pages/*.png, <out>/annotations.json, <out>/splits/{train,val}.json
Identifiants : MNM-350001 et suivants (plage des jeux jouets, voir commun/corpus.py).
"""
from __future__ import annotations

import argparse
import random
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import save_json  # noqa: E402

from commun.corpus import PLAGE_JOUET, doc_id_de_numero  # noqa: E402

W, H = 827, 1170  # A4 à 100 dpi : léger pour un test rapide
NOMS = ["NGONO", "TCHOUA", "MBARGA", "FOTSO", "KAMGA", "ESSOMBA", "NJOYA", "ABENA", "DJOUMESSI", "NANA"]
PRENOMS = ["Jean", "Aline", "Paul", "Brice", "Carine", "Yves", "Estelle", "Hervé", "Laure", "Serge"]
MOTS = ["SYSTÈME", "D'ARCHIVAGE", "INTELLIGENT", "DÉTECTION", "DES", "ZONES", "RÉSEAUX", "NEURONES",
        "APPRENTISSAGE", "PROFOND", "POUR", "LA", "GESTION", "DOCUMENTS", "UNIVERSITAIRES", "ANALYSE"]


def font(size: int):
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)


def bloc(draw, lines, x_center, y, size, rng):
    """Dessine des lignes centrées ; renvoie la boîte englobante [x, y, w, h]."""
    f = font(size)
    x0, y0, x1, y1 = 10**9, y, 0, y
    for line in lines:
        l, t, r, b = draw.textbbox((0, 0), line, font=f)
        lw = r - l
        x = int(x_center - lw / 2 + rng.randint(-8, 8))
        draw.text((x, y), line, fill=(rng.randint(0, 40),) * 3, font=f)
        bb = draw.textbbox((x, y), line, font=f)
        x0, x1, y1 = min(x0, bb[0]), max(x1, bb[2]), bb[3]
        y = bb[3] + int(size * 0.4)
    return [x0, y0 + (draw.textbbox((0, y0), lines[0], font=f)[1] - y0), x1 - x0, y1 - y0], y


def page(rng: random.Random):
    img = Image.new("RGB", (W, H), tuple(rng.randint(235, 255) for _ in range(3)))
    d = ImageDraw.Draw(img)
    cx = W // 2 + rng.randint(-30, 30)
    y = rng.randint(40, 90)
    for line in ["RÉPUBLIQUE DU CAMEROUN", "UNIVERSITÉ DE DOUALA", "ÉCOLE NATIONALE SUPÉRIEURE POLYTECHNIQUE"]:
        _, y = bloc(d, [line], cx, y, 16, rng)
    y += rng.randint(60, 140)
    d.text((cx - 40, y), "THÈME :", fill=(0, 0, 0), font=font(18))
    y += 35
    mots = rng.sample(MOTS, rng.randint(5, 10))
    titre = [" ".join(mots[i:i + 3]) for i in range(0, len(mots), 3)]
    boites = []
    bb, y = bloc(d, titre, cx, y, rng.randint(22, 28), rng)
    boites.append({"label": "titre", "bbox": bb})
    y += rng.randint(50, 120)
    d.text((80, y), "Présenté par :", fill=(0, 0, 0), font=font(16))
    y += 28
    auteurs = [f"{rng.choice(NOMS)} {rng.choice(PRENOMS)}" for _ in range(rng.randint(1, 3))]
    bb, y = bloc(d, auteurs, 260, y, 18, rng)
    boites.append({"label": "auteurs", "bbox": bb})
    y += rng.randint(30, 80)
    if rng.random() < 0.9:  # parfois pas d'encadrants : la classe est alors absente
        d.text((W - 400, y), "Sous la direction de :", fill=(0, 0, 0), font=font(16))
        y += 28
        enc = [f"{rng.choice(['Dr', 'Pr'])} {rng.choice(NOMS)} {rng.choice(PRENOMS)}" for _ in range(rng.randint(1, 2))]
        bb, y = bloc(d, enc, W - 260, y, 18, rng)
        boites.append({"label": "encadrants", "bbox": bb})
    an = rng.randint(2012, 2025)
    yy = max(y + 60, H - rng.randint(90, 160))
    # Guide d'annotation : la boîte « annee » n'englobe que les chiffres, pas le libellé.
    f = font(17)
    prefixe = "Année académique "
    x = cx - 150 + rng.randint(-10, 10)
    d.text((x, yy), prefixe, fill=(0, 0, 0), font=f)
    x2 = d.textbbox((x, yy), prefixe, font=f)[2]
    d.text((x2, yy), f"{an - 1}-{an}", fill=(0, 0, 0), font=f)
    x0, y0, x1, y1 = d.textbbox((x2, yy), f"{an - 1}-{an}", font=f)
    boites.append({"label": "annee", "bbox": [x0, y0, x1 - x0, y1 - y0]})
    return img, boites


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--n", type=int, default=60)
    p.add_argument("--seed", type=int, default=42)
    a = p.parse_args()
    rng = random.Random(a.seed)
    (a.out / "pages").mkdir(parents=True, exist_ok=True)
    ann, ids = [], []
    for i in range(a.n):
        doc_id = doc_id_de_numero(PLAGE_JOUET[0] + i)
        img, boites = page(rng)
        img.save(a.out / "pages" / f"{doc_id}.png")
        ann.append({"doc_id": doc_id, "largeur": W, "hauteur": H, "boites": boites})
        ids.append(doc_id)
    n_val = max(1, a.n // 5)
    save_json(ann, a.out / "annotations.json")
    save_json(ids[n_val:], a.out / "splits" / "train.json")
    save_json(ids[:n_val], a.out / "splits" / "val.json")
    print(f"{a.n} pages dans {a.out}")


if __name__ == "__main__":
    main()
