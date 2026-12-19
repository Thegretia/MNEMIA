"""
creer_depot.py - Construit un dépôt propre et sans doublons à partir de
resultats_v2/typologie_v2.csv (produit par analyse_corpus_v2.py).

Les fichiers d'origine sont seulement COPIES, jamais modifiés ni supprimés.

Usage :
  python creer_depot.py DONNEES resultats_v2 ..\\DEPOT_MNEMIA
"""
import csv
import os
import re
import shutil
import sys
from collections import Counter
from pathlib import Path

# Où ranger chaque catégorie de PDF
DOSSIERS_PDF = {
    "natif": "01_PDF_natifs",            # texte copiable
    "scan_pur": "02_PDF_scannes",        # images de pages : travail OCR
    "scan_avec_ocr": "02_PDF_scannes",   # scan avec une couche OCR : reste un scan
    "mixte_natif_scan": "03_PDF_mixtes",
    "non_identifie": "06_a_verifier",
}


def chemin_long(p):
    """Contourne la limite Windows des 260 caractères."""
    p = os.path.abspath(p)
    if os.name == "nt" and not p.startswith("\\\\?\\"):
        return "\\\\?\\" + p
    return p


def ordre_naturel(texte):
    """Trie page2 avant page10."""
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", texte)]


def copier(source, cible):
    """Crée le dossier si besoin, puis copie le fichier."""
    os.makedirs(chemin_long(cible.parent), exist_ok=True)
    shutil.copy2(chemin_long(source), chemin_long(cible))


def main(src, resultats, dest):
    src, resultats, dest = Path(src), Path(resultats), Path(dest)
    # Sécurité : on n'écrit jamais dans un dossier déjà rempli
    if dest.exists() and any(dest.iterdir()):
        sys.exit(f"Le dossier {dest} n'est pas vide : supprimez-le ou choisissez un autre nom.")

    # Lecture du résultat de l'analyse (une ligne par fichier)
    with open(resultats / "typologie_v2.csv", encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f, delimiter=";"))
    lignes.sort(key=lambda l: ordre_naturel(l["fichier"]))

    index, correspondance, bilan = [], [], Counter()
    lots, pages_par_lot = {}, Counter()

    for l in lignes:
        source = src / l["fichier"].replace("\\", os.sep)
        ext = l["extension"].lower()
        nom = source.name

        # 1) On écarte les doublons exacts, les fichiers vides et les fichiers techniques
        if l["statut_doublon"] != "unique":
            bilan["ignorés : doublons"] += 1
            continue
        if not os.path.exists(chemin_long(source)):
            bilan["ATTENTION : introuvables"] += 1
            continue
        if os.path.getsize(chemin_long(source)) == 0:
            bilan["ignorés : fichiers vides"] += 1
            continue
        if ext in (".py", ".ini", ".tmp") or nom.startswith("~$"):
            bilan["ignorés : fichiers techniques"] += 1
            continue

        # 2) Choix du dossier et du nouveau nom (neutre, sans nom de personne)
        if ext == ".pdf":
            identifiant = f"MEM-{l['id']}"
            dossier = DOSSIERS_PDF.get(l["categorie"], "06_a_verifier")
            relatif = Path(dossier) / f"{identifiant}.pdf"
        elif l["categorie"] == "image_hors_pdf":
            # Les photos d'un même dossier forment un "lot" : on garde l'ordre des pages
            parent = str(source.parent)
            lot = lots.setdefault(parent, f"LOT-{len(lots) + 1:03d}")
            pages_par_lot[lot] += 1
            identifiant = f"{lot}_p{pages_par_lot[lot]:03d}"
            dossier = "04_images"
            relatif = Path(dossier) / lot / f"{identifiant}{ext}"
        else:
            bilan["autres"] += 1
            identifiant = f"DOC-{bilan['autres']:03d}"
            dossier = "05_autres_documents"
            relatif = Path(dossier) / f"{identifiant}{ext}"

        # 3) Copie et enregistrement dans l'index
        copier(source, dest / relatif)
        bilan[dossier] += 1
        index.append({"id": identifiant, "chemin": relatif.as_posix(), "categorie": l["categorie"],
                      "pages": l.get("pages", ""), "sha256": l["sha256_court"]})
        correspondance.append({"id": identifiant, "origine": l["fichier"]})

    def ecrire(chemin, colonnes, contenu):
        with open(chemin, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=colonnes, delimiter=";")
            w.writeheader()
            w.writerows(contenu)

    dest.mkdir(parents=True, exist_ok=True)
    # L'index part sur le Drive ; la correspondance (noms d'origine) reste chez vous
    ecrire(dest / "index.csv", ["id", "chemin", "categorie", "pages", "sha256"], index)
    ecrire(resultats / "correspondance_privee.csv", ["id", "origine"], correspondance)

    (dest / "LISEZMOI.txt").write_text(
        "DEPOT MNEMIA - usage interne à l'équipe, ne jamais publier sur GitHub\n\n"
        "01_PDF_natifs        texte copiable directement (GRU, extraction native)\n"
        "02_PDF_scannes       pages en images (OCR, détection de zones)\n"
        "04_images            photos ou scans de pages, un dossier par lot\n"
        "05_autres_documents  Word, PowerPoint : contenu à trier\n"
        "index.csv            liste des fichiers : identifiant, chemin, catégorie, pages\n\n"
        "Seuls les doublons exacts sont retirés : un même mémoire scanné deux fois\n"
        "peut encore apparaître deux fois. Classement automatique, à signaler si faux.\n",
        encoding="utf-8")

    print("\nBILAN")
    for cle, n in sorted(bilan.items()):
        if cle != "autres":
            print(f"  {cle:<32}{n:>5}")
    print(f"\nDépôt créé : {dest.resolve()}")


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    main(*sys.argv[1:])