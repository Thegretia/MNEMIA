
import argparse
import csv
import json
from pathlib import Path


def convertir_ligne(ligne):
    nom = Path(ligne["nom_fichier"])
    extension = nom.suffix.lower()

    # Conversion des valeurs
    origine = {
        "real": "reel",
        "synthetic": "synthetique"
    }.get(ligne["source_kind"])

    split = {
        "train": "train",
        "validation": "val",
        "test": "test"
    }.get(ligne["split"])

    type_reel = ligne["document_type"]

    if extension == ".pdf":
        support = "pdf_scanne"  # Valeur provisoire
    elif extension in (".jpg", ".jpeg", ".png"):
        support = "photo"  # Valeur provisoire
    else:
        raise ValueError(f"Extension non supportée : {extension}")

    if not origine:
        raise ValueError(f"Origine invalide : {ligne['source_kind']}")

    if not split:
        raise ValueError(f"Split invalide : {ligne['split']}")

    if type_reel not in ("memoire", "autre"):
        raise ValueError(f"Type de document invalide : {type_reel}")

    return {
        "doc_id": nom.stem,
        "chemin": ligne["chemin_relatif"].replace("\\", "/"),
        "split": split,
        "type_reel": type_reel,
        "origine": origine,
        "support": support
    }


def construire_json(entree, sortie):
    documents = []
    identifiants = set()

    with open(entree, "r", encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier)

        champs_requis = {
            "nom_fichier",
            "chemin_relatif",
            "source_kind",
            "document_type",
            "split"
        }

        if not champs_requis.issubset(lecteur.fieldnames or []):
            raise ValueError("Colonnes manquantes dans le CSV.")

        for numero, ligne in enumerate(lecteur, start=2):
            document = convertir_ligne(ligne)

            if document["doc_id"] in identifiants:
                raise ValueError(
                    f"Identifiant dupliqué à la ligne {numero} : "
                    f"{document['doc_id']}"
                )

            identifiants.add(document["doc_id"])
            documents.append(document)

    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)

    with open(sortie, "w", encoding="utf-8") as fichier:
        json.dump(documents, fichier, indent=4, ensure_ascii=False)

    print(f"{len(documents)} document(s) exporté(s).")
    print(f"Manifest JSON créé : {sortie}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Conversion du manifeste CSV vers documents.json"
    )

    parser.add_argument(
        "--entree",
        default="data/manifest_fusionne.csv"
    )

    parser.add_argument(
        "--sortie",
        default="data/documents.json"
    )

    args = parser.parse_args()

    try:
        construire_json(args.entree, args.sortie)
    except (ValueError, KeyError, FileNotFoundError) as erreur:
        print(f"ERREUR : {erreur}")
