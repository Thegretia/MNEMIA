#!/usr/bin/env python3
"""Renomme des fichiers d'un lot nommé (labels YOLO, images, annotations) vers l'identifiant de la chaîne.

Anciennes formes reconnues dans le nom du fichier, pour le lot donné (--lot, voir commun/corpus.py) :
  SYN-MEM-0007        -> couverture source du lot          lot60b : MNM-202007
  SYN-MEM-0007_SCAN   -> son scan simulé (source + 500000) lot60b : MNM-702007
  DOC-<16 hex>        -> identifiant du manifeste d'Aelle, retrouvé par --index (pages_index.csv
                         de l'ancien rendu_pages.py : colonnes document_id, id_synthetique)
Le fichier reçoit le nom des pages de la chaîne : <doc_id>_p1<ext> (labels, images de page 1).

Usage :
  python renommer_vers_doc_id.py --lot lot60b --src labels/ --out labels_mnm/ [--ext .txt] [--index pages_index.csv]
Les fichiers sans correspondance sont listés et non copiés (code de sortie 1). La table de correspondance
appliquée est écrite dans <out>/correspondance_identifiants.csv.
"""
import argparse
import csv
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from commun.corpus import LOTS, id_lot, id_scan_simule

MOTIF_SYN = re.compile(r"SYN-MEM-(\d{4})(_SCAN)?")
MOTIF_DOC = re.compile(r"DOC-[0-9a-f]{16}")


def nouvel_identifiant(nom: str, lot, doc_vers_syn: dict[str, str]) -> str | None:
    doc = MOTIF_DOC.search(nom)
    if doc and doc.group(0) in doc_vers_syn:
        nom = doc_vers_syn[doc.group(0)]
    syn = MOTIF_SYN.search(nom)
    if not syn:
        return None
    source = id_lot(lot, int(syn.group(1)))
    return id_scan_simule(source) if syn.group(2) else source


def lire_index(chemin: Path | None) -> dict[str, str]:
    """Ancien pages_index.csv : DOC-… -> SYN-MEM-…_SCAN (les PDF du lot étaient les scans)."""
    if chemin is None:
        return {}
    with open(chemin, encoding="utf-8-sig", newline="") as flux:
        return {r["document_id"]: r["id_synthetique"] + "_SCAN" for r in csv.DictReader(flux)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lot", required=True, help=f"nom ({', '.join(LOTS)}) ou numéro 0 à 99")
    ap.add_argument("--src", required=True, type=Path)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--index", type=Path, help="ancien pages_index.csv, pour les noms DOC-…")
    ap.add_argument("--ext", default=None, help="n'agir que sur cette extension (ex. .txt)")
    a = ap.parse_args(argv)
    lot = int(a.lot) if a.lot.isdigit() else a.lot
    doc_vers_syn = lire_index(a.index)
    a.out.mkdir(parents=True, exist_ok=True)
    correspondances, sans = [], []
    for f in sorted(a.src.iterdir()):
        if not f.is_file() or (a.ext and f.suffix.lower() != a.ext) or f.name.lower() == "classes.txt":
            continue
        doc_id = nouvel_identifiant(f.name, lot, doc_vers_syn)
        if doc_id is None:
            sans.append(f.name)
            continue
        nouveau = f"{doc_id}_p1{f.suffix}"
        shutil.copy2(f, a.out / nouveau)
        correspondances.append([f.name, nouveau, doc_id])
    with open(a.out / "correspondance_identifiants.csv", "w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.writer(flux)
        ecrivain.writerow(["ancien_nom", "nouveau_nom", "doc_id"])
        ecrivain.writerows(correspondances)
    print(f"{len(correspondances)} fichiers renommés dans {a.out} ; {len(sans)} sans correspondance")
    for n in sans[:10]:
        print("  sans correspondance :", n)
    return 1 if sans else 0


if __name__ == "__main__":
    sys.exit(main())
