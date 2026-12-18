"""Contrôle un export YOLO : python -m sous_axe_1_3_detection.format_yolo.verifier_export images/ labels/

Règles : regles_boites.py (protocole v1.1, une boîte par classe et par page).
"""
import sys
from collections import Counter
from pathlib import Path

try:  # python -m sous_axe_1_3_detection.format_yolo.verifier_export
    from .regles_boites import CLASSES, verifier_fichier
except ImportError:  # python verifier_export.py, depuis ce dossier
    from regles_boites import CLASSES, verifier_fichier

NOMS = CLASSES


def verifier(images, labels):
    imgs = {p.stem for p in Path(images).iterdir()
            if p.suffix.lower() in {".png", ".jpg", ".jpeg"}}
    txts = {p.stem: p for p in Path(labels).glob("*.txt") if p.name != "classes.txt"}
    erreurs = [f"{s} : image sans fichier .txt" for s in sorted(imgs - set(txts))]
    erreurs += [f"{s} : .txt sans image" for s in sorted(set(txts) - imgs)]
    stats = Counter()
    for stem, chemin in sorted(txts.items()):
        lignes = chemin.read_text(encoding="utf-8").splitlines()
        erreurs += [f"{stem}.txt {e}" for e in verifier_fichier(lignes)]
        for ligne in lignes:
            premier = ligne.split()[:1]
            if premier and premier[0].isdecimal() and int(premier[0]) < len(NOMS):
                stats[NOMS[int(premier[0])]] += 1
    return erreurs, stats


if __name__ == "__main__":
    erreurs, stats = verifier(sys.argv[1], sys.argv[2])
    print("\n".join(erreurs) or "Aucune erreur.")
    print("Boîtes par classe :", {n: stats[n] for n in NOMS})
    sys.exit(1 if erreurs else 0)
