"""Prépare apport.csv (source_kind + document_type) à partir du manifeste.

À lancer dans sous_axe_1_1_corpus/manifeste, à côté de fusionner_colonnes.py.

Deux façons de dire quel document est un mémoire ou un autre :

  1) par dossier : le premier dossier du chemin est la classe
        memoire/doc1.pdf   -> memoire
        autre/lettre2.pdf  -> autre
        python preparer_apport_labels.py --manifeste manifest.csv --sortie apport.csv \
               --source-kind synthetic --regle-dossier

  2) par fichier d'étiquettes (colonnes : chemin_relatif, document_type)
        python preparer_apport_labels.py --manifeste manifest.csv --sortie apport.csv \
               --source-kind synthetic --etiquettes etiquettes.csv

Puis :
        python fusionner_colonnes.py --manifeste manifest.csv --apport apport.csv --sortie manifest_fusionne.csv
        python verifier_manifeste.py --entree <dossier_des_documents> --manifeste manifest_fusionne.csv

Rien n'est deviné : un document sans étiquette, illisible, vide ou aux étiquettes
contradictoires est signalé, jamais étiqueté en silence.
"""
import argparse
import csv
import sys
from collections import Counter, defaultdict
from pathlib import PurePosixPath

CLASSES = {"memoire", "autre", "incertain"}


def lire_manifeste(chemin):
    with open(chemin, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def lire_etiquettes(chemin):
    with open(chemin, newline="", encoding="utf-8-sig") as f:
        lecteur = csv.DictReader(f)
        if not lecteur.fieldnames or not {"chemin_relatif", "document_type"} <= set(lecteur.fieldnames):
            sys.exit("etiquettes.csv doit avoir les colonnes chemin_relatif et document_type")
        return {l["chemin_relatif"].strip(): l["document_type"].strip().lower() for l in lecteur}


def etiquette_par_dossier(chemin_relatif):
    parties = PurePosixPath(chemin_relatif).parts
    return parties[0].lower() if len(parties) > 1 else ""


def main():
    p = argparse.ArgumentParser(description="Prépare apport.csv pour fusionner_colonnes.py")
    p.add_argument("--manifeste", required=True)
    p.add_argument("--sortie", required=True)
    p.add_argument("--source-kind", required=True, choices=["synthetic", "real"],
                   help="provenance du corpus (le projet n'utilise que du synthétique)")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--regle-dossier", action="store_true")
    g.add_argument("--etiquettes")
    a = p.parse_args()

    lignes = lire_manifeste(a.manifeste)
    etiquettes = lire_etiquettes(a.etiquettes) if a.etiquettes else None

    par_doc = defaultdict(set)      # document_id -> classes proposées
    problemes = []                  # (chemin, raison)
    ignores = Counter()

    for l in lignes:
        chemin = l["chemin_relatif"]
        if l["etat_lecture"] != "ok" or "fichier_vide" in l["anomalie"].split(";"):
            problemes.append((chemin, f"non étiqueté : fichier {l['etat_lecture']} ({l['anomalie'] or 'sans détail'})"))
            ignores["illisible_ou_vide"] += 1
            continue
        classe = etiquettes.get(chemin, "") if etiquettes is not None else etiquette_par_dossier(chemin)
        if classe == "":
            problemes.append((chemin, "sans étiquette"))
            ignores["sans_etiquette"] += 1
            continue
        if classe not in CLASSES:
            problemes.append((chemin, f"classe inconnue : '{classe}' (permis : {sorted(CLASSES)})"))
            ignores["classe_inconnue"] += 1
            continue
        par_doc[l["document_id"]].add(classe)

    conflits = {d: c for d, c in par_doc.items() if len(c) > 1}
    for d, c in conflits.items():
        problemes.append((d, f"étiquettes contradictoires pour des copies exactes : {sorted(c)}"))

    sortie = [{"document_id": d, "source_kind": a.source_kind, "document_type": next(iter(c))}
              for d, c in sorted(par_doc.items()) if d not in conflits]
    with open(a.sortie, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["document_id", "source_kind", "document_type"])
        w.writeheader()
        w.writerows(sortie)

    repartition = Counter(r["document_type"] for r in sortie)
    print(f"{len(sortie)} documents étiquetés écrits dans {a.sortie} : {dict(repartition)}")
    if repartition.get("incertain"):
        print(f"ATTENTION : {repartition['incertain']} document(s) 'incertain'. "
              "À trancher avant les splits : seuls 'memoire' et 'autre' sont acceptés.")
    if len(repartition) < 2 or not {"memoire", "autre"} <= set(repartition):
        print("ATTENTION : les deux classes memoire et autre ne sont pas toutes présentes.")
    if problemes:
        print(f"\n{len(problemes)} point(s) à traiter (aucun de ces documents n'est dans apport.csv) :")
        for chemin, raison in problemes:
            print(f"  - {chemin} : {raison}")
        sys.exit(1)


if __name__ == "__main__":
    main()
