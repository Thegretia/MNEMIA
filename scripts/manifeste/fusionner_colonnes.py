"""Fusionne source_kind, document_type et split dans le manifeste, par document_id.

Usage : python fusionner_colonnes.py --manifeste manifest.csv --apport apport.csv --sortie manifest_fusionne.csv
apport.csv : une colonne document_id et au moins une colonne parmi
source_kind, document_type, split. Rien n'est ecrase : un conflit est une erreur.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

from inventaire import COLONNES

A_REMPLIR = ["source_kind", "document_type", "split"]


def fusionner(manifeste, apport):
    with open(manifeste, newline="", encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        if lecteur.fieldnames != COLONNES:
            return None, [f"colonnes du manifeste incorrectes : {lecteur.fieldnames}"], {}
        lignes = list(lecteur)
    with open(apport, newline="", encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        champs = lecteur.fieldnames or []
        lignes_apport = list(lecteur)

    erreurs = []
    if "document_id" not in champs:
        return None, ["colonne document_id absente de l'apport"], {}
    colonnes = [c for c in champs if c in A_REMPLIR]
    inconnues = [c for c in champs if c != "document_id" and c not in A_REMPLIR]
    if not colonnes:
        erreurs.append("aucune colonne source_kind, document_type ou split dans l'apport")
    if inconnues:
        erreurs.append(f"colonnes ignorees non autorisees : {inconnues}")

    ids = {l["document_id"] for l in lignes}
    valeurs = {}  # (document_id, colonne) -> valeur
    for numero, a in enumerate(lignes_apport, start=2):
        identifiant = (a.get("document_id") or "").strip()
        if identifiant not in ids:
            erreurs.append(f"apport ligne {numero} : document_id absent du manifeste")
            continue
        for col in colonnes:
            v = (a.get(col) or "").strip()
            if not v:
                continue
            cle = (identifiant, col)
            if cle in valeurs and valeurs[cle] != v:
                erreurs.append(f"apport ligne {numero} : {col} contradictoire pour un meme document_id")
            valeurs[cle] = v

    remplis = Counter()
    for l in lignes:
        for col in colonnes:
            v = valeurs.get((l["document_id"], col))
            if v is None:
                continue
            if l[col] and l[col] != v:
                erreurs.append(f"conflit sur {col} pour un document_id deja rempli")
                continue
            if not l[col]:
                l[col] = v
                remplis[col] += 1
    return lignes, erreurs, remplis


def main():
    p = argparse.ArgumentParser(description="Fusion des colonnes de l'equipe")
    p.add_argument("--manifeste", required=True)
    p.add_argument("--apport", required=True)
    p.add_argument("--sortie", required=True)
    a = p.parse_args()
    lignes, erreurs, remplis = fusionner(a.manifeste, a.apport)
    for e in erreurs:
        print("ERREUR -", e)
    if erreurs or lignes is None:
        print("Rien n'est ecrit.")
        sys.exit(1)
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    with open(a.sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(lignes)
    print("Lignes remplies :", dict(remplis) or "aucune")


if __name__ == "__main__":
    main()
