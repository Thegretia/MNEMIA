"""Index d'entrée du classifieur : doc_id, label, image, texte (+ empreinte de l'image).

Usage (depuis ai-service/axe1) : python -m sous_axe_1_2_classification.construire_index
Le texte vient des champs synthétiques (vérité terrain), pas d'un OCR.
Un split absent reste vide : il est attribué par le responsable des splits.
"""
import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

COLONNES = ["doc_id", "label", "split", "image", "texte", "sha256_image"]
LABELS = {"memoire", "autre"}


def texte_des_champs(fields):
    morceaux = []
    for nom in ("THEME", "AUTEURS", "ENCADRANTS", "ANNEE"):
        valeur = fields.get(nom, {}).get("text", "")
        morceaux += valeur if isinstance(valeur, list) else [valeur]
    return " ".join(m.strip() for m in morceaux if m.strip())


def lire_splits(chemin):
    if not chemin:
        return {}
    with open(chemin, encoding="utf-8-sig", newline="") as f:
        return {l["doc_id"]: l["split"] for l in csv.DictReader(f)}


def construire(source, splits):
    source = Path(source)
    lignes, vus = [], set()
    with open(source / "index.csv", encoding="utf-8-sig", newline="") as f:
        for l in csv.DictReader(f):
            doc_id = l["doc_id"]
            if doc_id in vus:
                raise ValueError(f"doc_id en double : {doc_id}")
            vus.add(doc_id)
            if l["source_kind"] != "synthetic":
                raise ValueError(f"{doc_id} : document non synthétique")
            if l["label"] not in LABELS:
                raise ValueError(f"{doc_id} : label inconnu {l['label']!r}")
            image = source / l["image"]
            champs = source / l["fields"]
            for p in (image, champs):
                if not p.is_file():
                    raise ValueError(f"{doc_id} : fichier manquant {p}")
            fields = json.loads(champs.read_text(encoding="utf-8"))["fields"]
            lignes.append({
                "doc_id": doc_id,
                "label": l["label"],
                "split": splits.get(doc_id, ""),
                "image": image.as_posix(),
                "texte": texte_des_champs(fields),
                "sha256_image": hashlib.sha256(image.read_bytes()).hexdigest(),
            })
    return sorted(lignes, key=lambda x: x["doc_id"])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--source", default="sous_axe_1_1_corpus/exemples/couvertures")
    ap.add_argument("--splits", help="CSV doc_id,split")
    ap.add_argument("--sortie", default="resultats/1_2_classification/index_classifieur.csv")
    a = ap.parse_args()
    lignes = construire(a.source, lire_splits(a.splits))
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    with open(a.sortie, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} documents -> {a.sortie}")
    if {l["label"] for l in lignes} != LABELS:
        print("ATTENTION : une des classes memoire/autre est absente", file=sys.stderr)


if __name__ == "__main__":
    main()
