"""Convertit le manifeste fusionné (CSV) en documents.json pour les splits (tâche J1 de BEBEY).

Usage (depuis ai-service/axe1) :
    python -m sous_axe_1_1_corpus.manifeste.construire_documents_json --entree manifest_fusionne.csv --sortie documents.json

doc_id : la colonne document_id du manifeste, au format de la chaîne (MNM-XXXXXX : nom du fichier pour un
document synthétique, registre privé pour un document réel, voir manifeste/inventaire.py). Une ligne
hors contrat est refusée.
support : pdf_numerique, pdf_scanne ou pdf_mixte si une colonne type_document (sortie de
manifeste/typologie.py) est présente ; sinon « pdf » sans préjuger, « photo » pour une image.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

MOTIF_DOC_ID = re.compile(r"^MNM-[0-9]{6}$")  # contrat de l'axe 1 (commun/contrats.py)

SUPPORT_PAR_TYPE = {"numerique": "pdf_numerique", "scanne": "pdf_scanne", "mixte": "pdf_mixte"}


def convertir_ligne(ligne):
    nom = Path(ligne["nom_fichier"])
    extension = nom.suffix.lower()

    # Conversion des valeurs
    origine = {"real": "reel", "synthetic": "synthetique"}.get(ligne["source_kind"])

    split = {"train": "train", "validation": "val", "test": "test"}.get(ligne["split"])

    type_reel = ligne["document_type"]

    if extension == ".pdf":
        support = SUPPORT_PAR_TYPE.get(ligne.get("type_document", ""), "pdf")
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

    doc_id = (ligne.get("document_id") or "").strip()
    if not doc_id:
        raise ValueError(f"document_id vide pour {ligne['chemin_relatif']}")
    if not MOTIF_DOC_ID.match(doc_id):
        raise ValueError(f"document_id hors contrat (attendu MNM-XXXXXX) : {doc_id}")

    return {
        "doc_id": doc_id,
        "chemin": ligne["chemin_relatif"].replace("\\", "/"),
        "split": split,
        "type_reel": type_reel,
        "origine": origine,
        "support": support,
    }


def construire_json(entree, sortie):
    documents = []
    split_par_id: dict[str, str] = {}

    with open(entree, "r", encoding="utf-8-sig", newline="") as fichier:
        lecteur = csv.DictReader(fichier)

        champs_requis = {
            "nom_fichier",
            "chemin_relatif",
            "source_kind",
            "document_type",
            "split",
            "document_id",
        }

        if not champs_requis.issubset(lecteur.fieldnames or []):
            raise ValueError("Colonnes manquantes dans le CSV.")

        for numero, ligne in enumerate(lecteur, start=2):
            document = convertir_ligne(ligne)

            doc_id = document["doc_id"]
            if doc_id in split_par_id:
                # Copie exacte d'un document déjà exporté : une seule entrée, et le même split.
                if split_par_id[doc_id] != document["split"]:
                    raise ValueError(f"Copies exactes de {doc_id} dans deux splits (ligne {numero}) : fuite")
                continue

            split_par_id[doc_id] = document["split"]
            documents.append(document)

    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)

    with open(sortie, "w", encoding="utf-8") as fichier:
        json.dump(documents, fichier, indent=4, ensure_ascii=False)

    print(f"{len(documents)} document(s) exporté(s).")
    return documents
    print(f"Manifest JSON créé : {sortie}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Conversion du manifeste CSV vers documents.json")

    parser.add_argument("--entree", default="data/manifest_fusionne.csv")

    parser.add_argument("--sortie", default="data/documents.json")

    args = parser.parse_args()

    try:
        construire_json(args.entree, args.sortie)
    except (ValueError, KeyError, FileNotFoundError) as erreur:
        print(f"ERREUR : {erreur}")
        sys.exit(1)
