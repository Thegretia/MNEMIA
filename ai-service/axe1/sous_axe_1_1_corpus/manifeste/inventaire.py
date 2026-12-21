"""Inventaire d'un dossier de documents : une ligne par fichier, identifiant stable.

Usage (depuis ai-service/axe1) :
    python -m sous_axe_1_1_corpus.manifeste.inventaire --entree <dossier> --sortie manifest.csv \
        [--source-kind real|synthetic] [--registre <dossier privé>/registre_identifiants.json] [--bilan bilan.json]

Règles (voir docs/1_1_corpus/regles_identifiants.md) :
- tous les fichiers du dossier sont inventoriés, sauf les fichiers système
  (``.DS_Store``, ``Thumbs.db``, ``desktop.ini``, fichiers cachés) ;
- ``document_id`` est l'identifiant de la chaîne, ``MNM-XXXXXX`` :
  * document synthétique : lu dans le nom du fichier (``MNM-702001.pdf``) ; un nom sans identifiant
    reçoit l'anomalie ``identifiant_hors_contrat`` et un ``document_id`` vide ;
  * document réel (ou origine non précisée) : attribué par le registre privé, d'après le SHA-256 du
    contenu (plage ``MNM-400001`` à ``MNM-499999``) ; deux copies exactes ont le même identifiant, un
    renommage ou un déplacement ne le change pas. Le registre reste hors Git ;
- les PDF et les images sont ouverts pour vérifier qu'ils se lisent ;
- les autres formats sont gardés et signalés (Word à convertir, archive à extraire).
"""

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

import pymupdf

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from commun.corpus import RegistreIdentifiants, doc_id_depuis_nom

COLONNES = ["document_id", "nom_fichier", "chemin_relatif", "taille_octets",
            "sha256", "etat_lecture", "source_kind", "document_type",
            "split", "anomalie"]

# Formats lus par la chaîne (PDF et images de pages).
EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}
# Formats gardés à l'inventaire mais à traiter avant usage.
EXTENSIONS_A_CONVERTIR = {".doc", ".docx", ".odt", ".rtf", ".ppt", ".pptx"}
EXTENSIONS_ARCHIVES = {".zip", ".rar", ".7z", ".tar", ".gz"}
FICHIERS_SYSTEME = {".ds_store", "thumbs.db", "desktop.ini"}


def calculer_sha256(chemin):
    empreinte = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1024 * 1024), b""):
            empreinte.update(bloc)
    return empreinte.hexdigest()


def est_inventoriable(chemin, dossier):
    """Vrai pour tout fichier qui n'est ni caché ni un fichier système."""
    relatif = chemin.relative_to(dossier)
    if any(partie.startswith(".") for partie in relatif.parts):
        return False
    return chemin.is_file() and chemin.name.lower() not in FICHIERS_SYSTEME


def lister_fichiers(dossier):
    fichiers = [p for p in dossier.rglob("*") if est_inventoriable(p, dossier)]
    return sorted(fichiers, key=lambda p: p.relative_to(dossier).as_posix())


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
    suffixe = chemin.suffix.lower()
    if chemin.stat().st_size == 0:
        return "illisible", ["fichier_vide"]
    if suffixe == ".pdf":
        return lire_pdf(chemin)
    if suffixe in EXTENSIONS:
        return lire_image(chemin)
    if suffixe in EXTENSIONS_A_CONVERTIR:
        return "a_convertir", ["format_non_pdf"]
    if suffixe in EXTENSIONS_ARCHIVES:
        return "a_extraire", ["archive"]
    return "non_pris_en_charge", ["format_inconnu"]


def inventorier(dossier, source_kind="", registre=None):
    """``registre`` : RegistreIdentifiants des documents réels (en mémoire si absent)."""
    registre = registre if registre is not None else RegistreIdentifiants(None)
    lignes = []
    for chemin in lister_fichiers(dossier):
        ligne = dict.fromkeys(COLONNES, "")
        ligne["nom_fichier"] = chemin.name
        ligne["chemin_relatif"] = chemin.relative_to(dossier).as_posix()
        ligne["source_kind"] = source_kind
        try:
            ligne["taille_octets"] = chemin.stat().st_size
            ligne["sha256"] = calculer_sha256(chemin)
            ligne["etat_lecture"], anomalies = lire_fichier(chemin)
            if source_kind == "synthetic":
                ligne["document_id"] = doc_id_depuis_nom(chemin.name) or ""
                if not ligne["document_id"]:
                    anomalies.append("identifiant_hors_contrat")
            else:
                ligne["document_id"] = registre.identifiant(ligne["sha256"])
        except OSError:
            ligne["etat_lecture"], anomalies = "inaccessible", ["acces_impossible"]
        ligne["anomalie"] = ";".join(anomalies)
        lignes.append(ligne)

    # Signaler les doublons (copies exactes)
    compteur = Counter(l["sha256"] for l in lignes if l["sha256"])
    for ligne in lignes:
        if compteur[ligne["sha256"]] > 1:
            ligne["anomalie"] = ";".join(filter(None, [ligne["anomalie"], "doublon"]))
    return lignes


def bilan(lignes):
    """Chiffres agrégés de l'inventaire, sans aucun nom de fichier."""
    anomalies = Counter(c for l in lignes for c in l["anomalie"].split(";") if c)
    extensions = Counter(Path(l["nom_fichier"]).suffix.lower() or "(aucune)" for l in lignes)
    return {
        "fichiers": len(lignes),
        "identifiants_distincts": len({l["document_id"] for l in lignes if l["document_id"]}),
        "octets": sum(int(l["taille_octets"] or 0) for l in lignes),
        "etat_lecture": dict(sorted(Counter(l["etat_lecture"] for l in lignes).items())),
        "anomalies": dict(sorted(anomalies.items())),
        "extensions": dict(sorted(extensions.items())),
    }


def ecrire_manifeste(lignes, sortie):
    sortie = Path(sortie)
    sortie.parent.mkdir(parents=True, exist_ok=True)
    with open(sortie, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=COLONNES)
        writer.writeheader()
        writer.writerows(lignes)


def main():
    parser = argparse.ArgumentParser(description="Inventaire des documents d'un dossier")
    parser.add_argument("--entree", default="donnees_test", help="dossier des documents")
    parser.add_argument("--sortie", default="manifest.csv", help="fichier CSV produit")
    parser.add_argument("--source-kind", default="", choices=["", "real", "synthetic"],
                        help="valeur de la colonne source_kind")
    parser.add_argument("--bilan", help="fichier JSON des chiffres agrégés (sans noms)")
    parser.add_argument("--registre", help="registre privé des documents réels (défaut : registre_identifiants.json "
                                           "à côté du manifeste) ; à garder hors Git")
    args = parser.parse_args()

    dossier = Path(args.entree)
    if not dossier.is_dir():
        parser.error(f"dossier introuvable : {args.entree}")

    registre = None
    if args.source_kind != "synthetic":
        registre = RegistreIdentifiants(Path(args.registre) if args.registre
                                        else Path(args.sortie).parent / "registre_identifiants.json")
    lignes = inventorier(dossier, args.source_kind, registre)
    ecrire_manifeste(lignes, args.sortie)
    if registre is not None:
        registre.enregistrer()
    resume = bilan(lignes)
    if args.bilan:
        Path(args.bilan).parent.mkdir(parents=True, exist_ok=True)
        Path(args.bilan).write_text(json.dumps(resume, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    print("Fichiers inventoriés :", resume["fichiers"])
    print("Identifiants distincts :", resume["identifiants_distincts"])
    print("États de lecture :", resume["etat_lecture"])
    print("Anomalies :", resume["anomalies"] or "aucune")


if __name__ == "__main__":
    main()
