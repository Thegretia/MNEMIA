"""Vérifie les annotations YOLO du lot témoin. Usage : python verifier_lot_temoin.py"""
import math
import sys
from pathlib import Path

import yaml

DOSSIER = Path(__file__).resolve().parent / "lot_temoin"  # dossier du lot, à côté de ce script
EXTENSIONS = {".png", ".jpg", ".jpeg"}
TOLERANCE = 1e-6  # marge pour les arrondis
CLASSES_REPETABLES: set[str] = set()  # guide 1.1 : une seule boîte par classe et par page


def verifier_ligne(ligne, classes):
    """Renvoie (liste des erreurs, numéro de classe ou None)."""
    valeurs = ligne.split()
    if len(valeurs) != 5:
        return [f"5 valeurs attendues, {len(valeurs)} trouvées"], None

    erreurs, classe = [], None
    if valeurs[0].isdecimal() and int(valeurs[0]) in classes:
        classe = int(valeurs[0])
    else:
        erreurs.append(f"classe inconnue : {valeurs[0]}")

    try:
        xc, yc, w, h = (float(v) for v in valeurs[1:])
    except ValueError:
        return erreurs + ["coordonnée qui n'est pas un nombre"], classe

    if not all(math.isfinite(v) and 0 <= v <= 1 for v in (xc, yc, w, h)):
        erreurs.append("coordonnée hors de l'intervalle 0 à 1")
    elif w <= 0 or h <= 0:
        erreurs.append("largeur ou hauteur nulle")
    elif (xc - w / 2 < -TOLERANCE or xc + w / 2 > 1 + TOLERANCE
          or yc - h / 2 < -TOLERANCE or yc + h / 2 > 1 + TOLERANCE):
        erreurs.append("le rectangle dépasse de l'image")

    return erreurs, classe


def main():
    with open(DOSSIER / "classes.yaml", encoding="utf-8") as f:
        classes = yaml.safe_load(f)["names"]

    images = [p for p in (DOSSIER / "images").glob("*")
              if p.suffix.lower() in EXTENSIONS]
    noms_images = {p.stem for p in images}
    noms_labels = {p.stem for p in (DOSSIER / "labels").glob("*.txt")}

    erreurs, avertissements = [], []
    if not images:
        erreurs.append("aucune image trouvée dans images/")
    if len(images) != len(noms_images):
        erreurs.append("plusieurs images portent le même nom")
    for nom in sorted(noms_images - noms_labels):
        erreurs.append(f"{nom} : image sans annotation")
    for nom in sorted(noms_labels - noms_images):
        erreurs.append(f"{nom} : annotation sans image")

    total = 0
    for nom in sorted(noms_labels):
        texte = (DOSSIER / "labels" / f"{nom}.txt").read_text(encoding="utf-8")
        if not texte.strip():
            avertissements.append(
                f"{nom}.txt vide : vérifier que c'est un document « autre »")
        classes_vues, lignes_vues = set(), set()
        for numero, ligne in enumerate(texte.splitlines(), start=1):
            if not ligne.strip():
                continue
            total += 1
            problemes, classe = verifier_ligne(ligne, classes)
            valeurs = tuple(ligne.split())
            if valeurs in lignes_vues:
                problemes.append("ligne répétée à l'identique")
            elif classe in classes_vues and classes[classe] not in CLASSES_REPETABLES:
                problemes.append(f"classe {classes[classe]} en double")
            lignes_vues.add(valeurs)
            if classe is not None:
                classes_vues.add(classe)
            erreurs += [f"{nom}.txt, ligne {numero} : {p}" for p in problemes]

    for message in avertissements:
        print("AVERTISSEMENT -", message)
    for erreur in erreurs:
        print("ERREUR -", erreur)
    print(f"{len(images)} images, {total} annotations, "
          f"{len(erreurs)} erreur(s), {len(avertissements)} avertissement(s)")
    return 1 if erreurs else 0


if __name__ == "__main__":
    sys.exit(main())
