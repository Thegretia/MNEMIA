"""Contrôle un export YOLO : python verifier_export.py images/ labels/"""
import sys
from collections import Counter
from pathlib import Path

NOMS = ["theme", "auteurs", "encadrants", "annee"]


def verifier(images, labels):
    imgs = {p.stem for p in Path(images).iterdir()
            if p.suffix.lower() in {".png", ".jpg", ".jpeg"}}
    txts = {p.stem: p for p in Path(labels).glob("*.txt") if p.name != "classes.txt"}
    erreurs = [f"{s} : image sans fichier .txt" for s in sorted(imgs - set(txts))]
    erreurs += [f"{s} : .txt sans image" for s in sorted(set(txts) - imgs)]
    stats = Counter()
    for stem, chemin in sorted(txts.items()):
        vues = set()
        for i, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
            if not ligne.strip():
                continue
            try:
                c, *v = ligne.split()
                c = int(c)
                xc, yc, w, h = map(float, v)
                assert 0 <= c < len(NOMS), "classe inconnue"
                assert 0 < w <= 1 and 0 < h <= 1, "taille invalide"
                e = 1e-4
                assert xc - w / 2 >= -e and xc + w / 2 <= 1 + e, "hors image (x)"
                assert yc - h / 2 >= -e and yc + h / 2 <= 1 + e, "hors image (y)"
                assert c not in vues, "deux boîtes pour la même classe"
                vues.add(c)
                stats[NOMS[c]] += 1
            except (ValueError, AssertionError) as ex:
                erreurs.append(f"{stem}.txt ligne {i} : {ex}")
    return erreurs, stats


if __name__ == "__main__":
    erreurs, stats = verifier(sys.argv[1], sys.argv[2])
    print("\n".join(erreurs) or "Aucune erreur.")
    print("Boîtes par classe :", {n: stats[n] for n in NOMS})
    sys.exit(1 if erreurs else 0)
