"""Enrichit le manifest.csv avec les colonnes d'étiquetage et valide les valeurs.

Usage :
    python sous_axe_1_1_corpus/manifeste/enrichir_manifeste.py init  --in manifest.csv --out manifest_enrichi.csv
    python sous_axe_1_1_corpus/manifeste/enrichir_manifeste.py check --in manifest_enrichi.csv

`init` ajoute les colonnes manquantes sans toucher aux valeurs existantes.
`check` contrôle les valeurs autorisées et signale les déficits de classe.
"""
import argparse
import csv
import sys
from collections import Counter

NOUVELLES_COLONNES = [
    "source_kind", "document_type", "autorise", "source",
    "annee", "motif_incertain", "annotateur", "date_etiquetage",
]
VALEURS = {
    "source_kind": {"real", "synthetic"},
    "document_type": {"memoire", "autre", "incertain"},
    "autorise": {"oui", "non"},
    "source": {"archives_departement", "secretariat", "genere", "modele_public"},
}
MIN_AUTRE = 50  # seuil indicatif du sujet : ~50 documents "bruit"


def lire(chemin):
    with open(chemin, newline="", encoding="utf-8") as f:
        lecteur = csv.DictReader(f)
        return list(lecteur), lecteur.fieldnames or []


def ecrire(chemin, lignes, colonnes):
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)


def init(args):
    lignes, colonnes = lire(args.inp)
    for c in NOUVELLES_COLONNES:
        if c not in colonnes:
            colonnes.append(c)
    for ligne in lignes:
        for c in NOUVELLES_COLONNES:
            ligne.setdefault(c, "")
        # Par prudence, un document sans décision n'est pas autorisé.
        if not ligne["autorise"]:
            ligne["autorise"] = "non"
    ecrire(args.out, lignes, colonnes)
    print(f"{len(lignes)} documents ; colonnes ajoutées : {NOUVELLES_COLONNES}")


def check(args):
    lignes, colonnes = lire(args.inp)
    erreurs = []
    manquantes = [c for c in NOUVELLES_COLONNES if c not in colonnes]
    if manquantes:
        sys.exit(f"Colonnes manquantes : {manquantes}. Lance d'abord `init`.")

    ids = Counter(l.get("document_id", "") for l in lignes)
    for doc_id, n in ids.items():
        if n > 1:
            erreurs.append(f"{doc_id} : identifiant en double ({n} fois)")

    for l in lignes:
        doc = l.get("document_id", "?")
        for champ, permis in VALEURS.items():
            v = l[champ].strip()
            if v and v not in permis:
                erreurs.append(f"{doc} : {champ}='{v}' invalide")
        if l["autorise"] == "oui":
            for champ in ("source_kind", "document_type", "source"):
                if not l[champ].strip():
                    erreurs.append(f"{doc} : autorisé mais {champ} vide")
        if l["document_type"] == "incertain" and not l["motif_incertain"].strip():
            erreurs.append(f"{doc} : incertain sans motif")
        if l["annee"].strip() and not (
            l["annee"].isdigit() and len(l["annee"]) == 4
        ):
            erreurs.append(f"{doc} : annee='{l['annee']}' invalide")
        if l["source_kind"] == "synthetic" and l["source"] not in ("genere", ""):
            erreurs.append(f"{doc} : synthetic mais source='{l['source']}'")

    utilisables = [l for l in lignes if l["autorise"] == "oui"]
    types = Counter(l["document_type"] or "non_etiquete" for l in utilisables)
    prov = Counter(l["source_kind"] or "inconnu" for l in utilisables)
    print(f"Total : {len(lignes)} | autorisés : {len(utilisables)}")
    print("Types      :", dict(types))
    print("Provenance :", dict(prov))
    if types.get("autre", 0) < MIN_AUTRE:
        print(f"ATTENTION : seulement {types.get('autre', 0)} documents 'autre' "
              f"(cible ~{MIN_AUTRE}). Déficit de classe à signaler.")

    if erreurs:
        print(f"\n{len(erreurs)} erreur(s) :")
        for e in erreurs:
            print(" -", e)
        sys.exit(1)
    print("\nManifest valide.")


def main():
    p = argparse.ArgumentParser(description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("init")
    a.add_argument("--in", dest="inp", required=True)
    a.add_argument("--out", required=True)
    a.set_defaults(func=init)
    b = sp.add_parser("check")
    b.add_argument("--in", dest="inp", required=True)
    b.set_defaults(func=check)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
