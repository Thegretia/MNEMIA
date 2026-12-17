"""Convertit annotations.json (contrat 1.1) + splits en jeu de données YOLO.

Sortie :
    <out>/images/{train,val}/<doc_id>.<ext>   (lien symbolique ou copie)
    <out>/labels/{train,val}/<doc_id>.txt     (une ligne « classe cx cy w h » par boîte)
    <out>/data.yaml                            (à passer à train_yolo.py)

Le jeu scellé (test) n'est jamais converti ici : il n'est ouvert qu'une fois, le 19 décembre,
par le sous-axe 3.4.

Exemple :
    python contract_to_yolo.py \
        --annotations <annotations.json> \
        --splits-dir <splits> --images-dir /chemin/vers/pages_200dpi \
        --out ../../data/yolo
"""
from __future__ import annotations

import argparse
import shutil
import sys
from collections import Counter
from pathlib import Path

import yaml
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import CLASS_TO_ID, CLASSES, find_image, load_annotations, load_split_ids, xywh_to_yolo  # noqa: E402


def convert(annotations: Path, splits_dir: Path, images_dir: Path, out: Path,
            splits=("train", "val"), copy: bool = False, backgrounds_dir: Path | None = None) -> dict:
    ann = load_annotations(annotations)
    stats: dict = {"pages": Counter(), "boites": Counter(), "avertissements": []}
    warn = stats["avertissements"].append

    for split in splits:
        split_file = splits_dir / f"{split}.json"
        if not split_file.exists():
            warn(f"{split_file} absent : jeu {split} ignoré")
            continue
        img_out, lbl_out = out / "images" / split, out / "labels" / split
        img_out.mkdir(parents=True, exist_ok=True)
        lbl_out.mkdir(parents=True, exist_ok=True)

        for doc_id in load_split_ids(split_file):
            entry = ann.get(doc_id)
            if entry is None:
                continue  # document « autre » : pas d'annotation de zones
            src = find_image(images_dir, doc_id)
            if src is None:
                warn(f"{doc_id} : image introuvable dans {images_dir}")
                continue
            with Image.open(src) as im:
                W, H = im.size
            # Si l'image n'a pas la taille annotée (rendu à un autre dpi), on remet à l'échelle.
            aw, ah = entry.get("largeur") or W, entry.get("hauteur") or H
            sx, sy = W / aw, H / ah
            if abs(sx - 1) > 0.01 or abs(sy - 1) > 0.01:
                warn(f"{doc_id} : image {W}x{H} mais annotation {aw}x{ah}, remise à l'échelle")

            lines, seen = [], set()
            for b in entry.get("boites", []):
                label = b["label"]
                if label not in CLASS_TO_ID:
                    warn(f"{doc_id} : classe inconnue « {label} » ignorée")
                    continue
                if label in seen:
                    warn(f"{doc_id} : plusieurs boîtes « {label} » (règle : une par classe)")
                seen.add(label)
                x, y, w, h = b["bbox"]
                cx, cy, nw, nh = xywh_to_yolo([x * sx, y * sy, w * sx, h * sy], W, H)
                if nw <= 0 or nh <= 0:
                    warn(f"{doc_id} : boîte « {label} » vide ou hors image, ignorée")
                    continue
                lines.append(f"{CLASS_TO_ID[label]} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")
                stats["boites"][label] += 1

            dst = img_out / f"{doc_id}{src.suffix.lower()}"
            if dst.exists() or dst.is_symlink():
                dst.unlink()
            if copy:
                shutil.copy2(src, dst)
            else:
                dst.symlink_to(src.resolve())
            (lbl_out / f"{doc_id}.txt").write_text("\n".join(lines) + ("\n" if lines else ""), encoding="utf-8")
            stats["pages"][split] += 1

        # Pages « autre » en arrière-plan (étiquette vide) : réduisent les fausses détections.
        if backgrounds_dir and split == "train":
            for p in sorted(backgrounds_dir.iterdir()):
                if p.suffix.lower() in (".png", ".jpg", ".jpeg"):
                    dst = img_out / f"bg_{p.name}"
                    if not dst.exists():
                        shutil.copy2(p, dst) if copy else dst.symlink_to(p.resolve())
                    (lbl_out / f"bg_{p.stem}.txt").write_text("", encoding="utf-8")
                    stats["pages"]["train_fond"] += 1

    data_yaml = {
        "path": str(out.resolve()),
        "train": "images/train",
        "val": "images/val",
        "names": {i: c for i, c in enumerate(CLASSES)},
    }
    with open(out / "data.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(data_yaml, f, allow_unicode=True, sort_keys=False)
    return stats


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--annotations", type=Path, required=True)
    p.add_argument("--splits-dir", type=Path, required=True)
    p.add_argument("--images-dir", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--copy", action="store_true", help="copier les images au lieu de liens symboliques (Windows, Colab)")
    p.add_argument("--backgrounds-dir", type=Path, help="images de documents « autre » à ajouter au train sans boîte")
    a = p.parse_args()

    stats = convert(a.annotations, a.splits_dir, a.images_dir, a.out, copy=a.copy, backgrounds_dir=a.backgrounds_dir)
    print("Pages :", dict(stats["pages"]))
    print("Boîtes :", dict(stats["boites"]))
    for w in stats["avertissements"]:
        print("  ATTENTION", w)
    print(f"data.yaml écrit dans {a.out / 'data.yaml'}")


if __name__ == "__main__":
    main()
