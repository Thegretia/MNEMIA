import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path, PurePosixPath, PureWindowsPath

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from commun.corpus import MOTIF_DOC_ID, RegistreIdentifiants, doc_id_depuis_nom, plage_de

try:  # python -m sous_axe_1_1_corpus.manifeste.verifier_manifeste
    from .inventaire import COLONNES, calculer_sha256, lister_fichiers
except ImportError:  # python sous_axe_1_1_corpus/manifeste/verifier_manifeste.py
    from inventaire import COLONNES, calculer_sha256, lister_fichiers

ETATS = {"ok", "illisible", "protege", "inaccessible",
         "a_convertir", "a_extraire", "non_pris_en_charge"}
ANOMALIES = {"doublon", "pdf_corrompu", "pdf_protege", "pdf_repare",
             "fichier_vide", "acces_impossible", "image_corrompue",
             "format_non_pdf", "archive", "format_inconnu", "identifiant_hors_contrat"}
VALEURS = {"source_kind": {"", "real", "synthetic"},
           "document_type": {"", "memoire", "autre", "incertain"},
           "split": {"", "train", "validation", "test"}}


def verifier(dossier, manifeste, registre=None):
    """``registre`` (RegistreIdentifiants, facultatif) : l'identifiant d'un document réel doit y être
    associé à son SHA-256."""
    with open(manifeste, newline="", encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        if lecteur.fieldnames != COLONNES:
            return [f"colonnes incorrectes : {lecteur.fieldnames}"], 0
        lignes = list(lecteur)

    erreurs = []
    compteur = Counter(l["sha256"] for l in lignes if l["sha256"])
    chemins = set()

    for numero, l in enumerate(lignes, start=2):  # ligne 1 = titres
        def erreur(message):
            erreurs.append(f"ligne {numero} : {message}")

        if None in l or None in l.values():
            erreur("nombre de colonnes incorrect")
            continue

        relatif = l["chemin_relatif"]
        if relatif in chemins:
            erreur("chemin present deux fois")
        chemins.add(relatif)

        codes = [c for c in l["anomalie"].split(";") if c]
        if set(codes) - ANOMALIES:
            erreur("code d'anomalie inconnu")
        if l["etat_lecture"] not in ETATS:
            erreur("etat_lecture inconnu")
        for colonne, permises in VALEURS.items():
            if l[colonne] not in permises:
                erreur(f"valeur interdite dans {colonne}")

        sha = l["sha256"]
        if l["etat_lecture"] != "inaccessible":
            if not re.fullmatch(r"[0-9a-f]{64}", sha):
                erreur("sha256 mal forme")
            identifiant = l["document_id"]
            if l["source_kind"] == "synthetic":
                attendu = doc_id_depuis_nom(l["nom_fichier"]) or ""
                if identifiant != attendu:
                    erreur("document_id different de l'identifiant du nom de fichier")
                if not attendu and "identifiant_hors_contrat" not in codes:
                    erreur("nom sans identifiant MNM-XXXXXX non signale")
            elif not MOTIF_DOC_ID.match(identifiant) or plage_de(identifiant) != "reel":
                erreur("document_id hors de la plage des documents reels (MNM-400001 a MNM-499999)")
            elif registre is not None and registre.par_sha.get(sha) != identifiant:
                erreur("document_id absent du registre ou associe a un autre contenu")
        if (compteur[sha] > 1) != ("doublon" in codes):
            erreur("signalement doublon incorrect")

        if (not relatif or "\\" in relatif or ".." in PurePosixPath(relatif).parts
                or PurePosixPath(relatif).is_absolute()
                or PureWindowsPath(relatif).drive):
            erreur("chemin non relatif ou mal forme")
            continue

        chemin = dossier / relatif
        if l["nom_fichier"] != chemin.name:
            erreur("nom_fichier different du chemin")
        if not chemin.is_file():
            erreur(f"fichier manquant : {relatif}")
            continue
        try:
            if str(chemin.stat().st_size) != l["taille_octets"]:
                erreur(f"taille differente : {relatif}")
            if calculer_sha256(chemin) != sha:
                erreur(f"sha256 different : {relatif}")
        except OSError:
            erreur(f"acces impossible : {relatif}")

    # Deux copies exactes d'un document reel partagent le meme identifiant
    ids_par_sha = {}
    for l in lignes:
        if l["sha256"] and l["source_kind"] != "synthetic" and l["document_id"]:
            ids_par_sha.setdefault(l["sha256"], set()).add(l["document_id"])
    for sha, ids in ids_par_sha.items():
        if len(ids) > 1:
            erreurs.append(f"copies exactes avec des identifiants differents ({sha[:16]})")

    # Deux contenus differents ne doivent pas partager un identifiant
    paires = {(l["document_id"], l["sha256"]) for l in lignes if l["document_id"]}
    for identifiant, n in Counter(i for i, _ in paires).items():
        if n > 1:
            erreurs.append(f"collision d'identifiant : {identifiant}")

    # Des copies exactes ne doivent pas etre dans des splits differents
    splits = {}
    for l in lignes:
        if l.get("sha256") and l.get("split"):
            splits.setdefault(l["sha256"], set()).add(l["split"])
    for sha, s in splits.items():
        if len(s) > 1:
            erreurs.append(f"fuite possible : copies exactes dans des splits differents ({sha[:16]})")

    # Fichiers presents dans le dossier mais absents du manifeste
    for p in lister_fichiers(dossier):
        relatif = p.relative_to(dossier).as_posix()
        if relatif not in chemins:
            erreurs.append(f"fichier absent du manifeste : {relatif}")

    return erreurs, len(lignes)


def main():
    parser = argparse.ArgumentParser(description="Verification du manifeste")
    parser.add_argument("--entree", default="donnees_test", help="dossier des PDF")
    parser.add_argument("--manifeste", default="manifest.csv")
    parser.add_argument("--registre", help="registre prive des documents reels (facultatif)")
    args = parser.parse_args()

    dossier, manifeste = Path(args.entree), Path(args.manifeste)
    if not dossier.is_dir() or not manifeste.is_file():
        parser.error("dossier d'entree ou manifeste introuvable")

    registre = RegistreIdentifiants(Path(args.registre)) if args.registre else None
    erreurs, total = verifier(dossier, manifeste, registre)
    print("Lignes verifiees :", total)
    print("Erreurs :", len(erreurs))
    for e in erreurs:
        print(" ", e)
    sys.exit(1 if erreurs else 0)


if __name__ == "__main__":
    main()
