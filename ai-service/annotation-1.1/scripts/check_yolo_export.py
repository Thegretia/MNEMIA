#!/usr/bin/env python3
"""Vérifie un export d'annotations YOLO (Axe 1 - sous-axe 1.1 / 1.3).

Usage :
    python check_yolo_export.py --images dossier/images --labels dossier/labels --classes classes.yaml
    (si labels est omis, les .txt sont cherchés dans le dossier des images)

Contrôles : un .txt par image, 5 champs par ligne, ID de classe valide,
valeurs normalisées dans [0, 1], boîte à l'intérieur de l'image, doublons de classe.
Code de sortie : 0 si aucune erreur, 1 sinon (les avertissements ne bloquent pas).
Ne lit aucune donnée personnelle : seuls les noms de fichiers et les nombres sont utilisés.
"""
import argparse
import re
import sys
from collections import Counter
from pathlib import Path

IMG_EXT = {".jpg", ".jpeg", ".png"}
IGNORED_TXT = {"classes.txt", "readme.txt"}


def load_classes(path):
    names = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*(\d+)\s*:\s*([A-Za-z_]+)", line)
        if m:
            names[int(m.group(1))] = m.group(2)
    if not names:
        sys.exit(f"ERREUR : aucune classe lue dans {path}")
    return names


def check_classes_txt(labels_dir, names):
    f = Path(labels_dir) / "classes.txt"
    if not f.exists():
        return []
    found = [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()]
    expected = [names[i] for i in sorted(names)]
    if found != expected:
        return [f"classes.txt ({found}) différent de classes.yaml ({expected}) : ordre/noms à corriger"]
    return []


def check_label(path, names):
    errors, warnings, counts = [], [], Counter()
    lines = [l for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
    for n, line in enumerate(lines, 1):
        parts = line.split()
        if len(parts) != 5:
            errors.append(f"{path.name} l.{n}: {len(parts)} champs au lieu de 5")
            continue
        try:
            cid = int(parts[0])
            xc, yc, w, h = (float(p) for p in parts[1:])
        except ValueError:
            errors.append(f"{path.name} l.{n}: valeur non numérique")
            continue
        if cid not in names:
            errors.append(f"{path.name} l.{n}: classe {cid} inconnue")
            continue
        counts[cid] += 1
        if any(v < 0 or v > 1 for v in (xc, yc, w, h)):
            errors.append(f"{path.name} l.{n}: valeur hors de [0,1]")
        if w <= 0 or h <= 0:
            errors.append(f"{path.name} l.{n}: largeur/hauteur nulle ou négative")
        if xc - w / 2 < -1e-6 or xc + w / 2 > 1 + 1e-6 or yc - h / 2 < -1e-6 or yc + h / 2 > 1 + 1e-6:
            errors.append(f"{path.name} l.{n}: boîte qui dépasse de l'image")
    for cid, c in counts.items():
        if c > 1:
            warnings.append(f"{path.name}: {c} boîtes pour '{names[cid]}' (attendu : 1 par page)")
    absent = [names[i] for i in names if counts[i] == 0]
    return errors, warnings, absent


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels")
    ap.add_argument("--classes", required=True)
    a = ap.parse_args()

    names = load_classes(a.classes)
    img_dir = Path(a.images)
    lab_dir = Path(a.labels) if a.labels else img_dir
    images = {p.stem: p for p in img_dir.iterdir() if p.suffix.lower() in IMG_EXT}
    labels = {p.stem: p for p in lab_dir.glob("*.txt") if p.name.lower() not in IGNORED_TXT}

    errors, warnings, absences = [], [], {}
    errors += check_classes_txt(lab_dir, names)
    for stem in sorted(images.keys() - labels.keys()):
        errors.append(f"{images[stem].name}: aucun fichier .txt (annotation manquante)")
    for stem in sorted(labels.keys() - images.keys()):
        errors.append(f"{labels[stem].name}: aucune image correspondante")
    for stem in sorted(images.keys() & labels.keys()):
        e, w, absent = check_label(labels[stem], names)
        errors += e
        warnings += w
        if absent:
            absences[stem] = absent

    print(f"Images : {len(images)} | Annotations : {len(labels)}")
    print(f"Erreurs : {len(errors)} | Avertissements : {len(warnings)} | Pages avec zone(s) absente(s) : {len(absences)}")
    for m in errors:
        print("  [ERREUR]", m)
    for m in warnings:
        print("  [AVERT.]", m)
    for stem, absent in absences.items():
        print(f"  [ABSENCE] {stem}: pas de boîte pour {', '.join(absent)} -> à déclarer dans le registre du lot")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
