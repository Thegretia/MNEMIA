import argparse
import csv
import hashlib
from collections import Counter
from pathlib import Path

import pymupdf

COLONNES = ["document_id", "nom_fichier", "chemin_relatif", "taille_octets",
            "sha256", "etat_lecture", "source_kind", "document_type",
            "split", "anomalie"]


EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}


def calculer_sha256(chemin):
    empreinte = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1024 * 1024), b""):
            empreinte.update(bloc)
    return empreinte.hexdigest()


def lire_pdf(chemin):
    """Retourne l'état de lecture et la liste des anomalies."""
    with open(chemin, "rb") as f:
        debut = f.read(1024)
    if not debut:
        return "illisible", ["fichier_vide"]
    if b"%PDF-" not in debut:
        return "illisible", ["pdf_corrompu"]
    try:
        with pymupdf.open(chemin, filetype="pdf") as doc:
            if doc.needs_pass:
                return "protege", ["pdf_protege"]
            if doc.page_count == 0:
                return "illisible", ["pdf_corrompu"]
            for page in doc:
                page.get_text()
            return "ok", ["pdf_repare"] if doc.is_repaired else []
    except Exception:
        return "illisible", ["pdf_corrompu"]


def lire_image(chemin):
    """Retourne l'état de lecture et la liste des anomalies d'une image."""
    if chemin.stat().st_size == 0:
        return "illisible", ["fichier_vide"]
    try:
        pix = pymupdf.Pixmap(str(chemin))  # décode toute l'image
        if pix.width <= 0 or pix.height <= 0:
            return "illisible", ["image_corrompue"]
        return "ok", []
    except Exception:
        return "illisible", ["image_corrompue"]


def lire_fichier(chemin):
    if chemin.suffix.lower() == ".pdf":
        return lire_pdf(chemin)
    return lire_image(chemin)


def inventorier(dossier):
    fichiers = [p for p in dossier.rglob("*")
                if p.is_file() and p.suffix.lower() in EXTENSIONS]
    fichiers.sort(key=lambda p: p.relative_to(dossier).as_posix())

    lignes = []
    for chemin in fichiers:
        ligne = dict.fromkeys(COLONNES, "")
        ligne["nom_fichier"] = chemin.name
        ligne["chemin_relatif"] = chemin.relative_to(dossier).as_posix()
        try:
            ligne["taille_octets"] = chemin.stat().st_size
            ligne["sha256"] = calculer_sha256(chemin)
            ligne["document_id"] = "DOC-" + ligne["sha256"][:16]
            ligne["etat_lecture"], anomalies = lire_fichier(chemin)
        except OSError:
            ligne["etat_lecture"], anomalies = "inaccessible", ["acces_impossible"]
        ligne["anomalie"] = ";".join(anomalies)
        lignes.append(ligne)

    # Signaler les doublons
    compteur = Counter(l["sha256"] for l in lignes if l["sha256"])
    for ligne in lignes:
        if compteur[ligne["sha256"]] > 1:
            ligne["anomalie"] = ";".join(filter(None, [ligne["anomalie"], "doublon"]))
    return lignes


def main():
    parser = argparse.ArgumentParser(description="Inventaire des PDF et des images")
    parser.add_argument("--entree", default="donnees_test", help="dossier des PDF")
    parser.add_argument("--sortie", default="manifest.csv", help="fichier CSV produit")
    args = parser.parse_args()

    dossier = Path(args.entree)
    if not dossier.is_dir():
        parser.error(f"dossier introuvable : {args.entree}")

    lignes = inventorier(dossier)

    sortie = Path(args.sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES)
        writer.writeheader()
        writer.writerows(lignes)

    print("Fichiers inventoriés :", len(lignes))
    print("Anomalies :")
    for ligne in lignes:
        if ligne["anomalie"]:
            print(" ", ligne["document_id"], "->", ligne["anomalie"])


if __name__ == "__main__":
    main()
