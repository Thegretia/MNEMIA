#!/usr/bin/env python3
"""Répartit les couvertures en lots d'annotation et génère le registre d'assignation (Jour 2) - v2.

Usage (cas du lot60b : 4 annotateurs de 1.3, Kono contrôleur, 1er lot entièrement doublé) :
  python repartir_lots.py --covers pages/ \
      --annotateurs "TCHAKOENG,TCHATCHOUANG,DILANGUE,DJONTU" --controleur KONO \
      --taille-lot 15 --lot-double LOT01 --double 0.10 --seed 42 --date 2026-12-17 \
      --out registre_lots.csv

- mélange reproductible (graine), lots de taille fixe, attribution tournante aux annotateurs ;
- document_id : l'identifiant de la chaîne lu dans le nom de l'image (MNM-702001_p1.png -> MNM-702001) ;
  une image sans identifiant arrête le script (renommer d'abord avec renommer_vers_doc_id.py) ;
- --lot-double : lot(s) entièrement doublement annotés (échantillon contrôlé du Jour 2) ;
- --double : fraction supplémentaire tirée au hasard dans les AUTRES lots (défaut 0.10) ;
- --controleur : personne qui fait la 2e annotation de toutes les pages doublées (sinon : un
  annotateur différent tiré au hasard) ;
- --test-ids : retire du registre les documents du test scellé (à confier à 1.1 uniquement) ;
- ne copie ni ne lit aucune image : seuls les noms de fichiers sont utilisés.
"""
import argparse
import csv
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from commun.corpus import doc_id_depuis_nom

COLS = ["lot_id", "document_id", "image_file", "annotateur", "date_attribution", "double_annotation",
        "controleur", "statut", "zones_absentes", "nb_corrections", "commentaires"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--covers", required=True)
    ap.add_argument("--annotateurs", required=True, help="liste séparée par des virgules (min. 1 avec --controleur, sinon 2)")
    ap.add_argument("--controleur", default="", help="contrôleur unique pour la double annotation")
    ap.add_argument("--taille-lot", type=int, default=20)
    ap.add_argument("--lot-double", default="", help="ex. LOT01 ou LOT01,LOT02")
    ap.add_argument("--double", type=float, default=0.10, help="fraction doublée hors --lot-double (défaut 0.10)")
    ap.add_argument("--test-ids", default="", help="fichier test.txt : ces documents sont EXCLUS des lots (réservés à 1.1) et listés dans <sortie>_test_reserve.csv")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--date", required=True)
    ap.add_argument("--out", default="registre_lots.csv")
    a = ap.parse_args()

    people = [p.strip() for p in a.annotateurs.split(",") if p.strip()]
    ctrl_fixe = a.controleur.strip()
    if not ctrl_fixe and len(people) < 2:
        raise SystemExit("ERREUR : sans --controleur, il faut au moins 2 annotateurs")
    if ctrl_fixe and ctrl_fixe in people:
        raise SystemExit("ERREUR : le contrôleur ne doit pas figurer parmi les annotateurs")
    imgs = sorted(p for p in Path(a.covers).iterdir() if p.suffix.lower() in {".jpg", ".jpeg", ".png"})
    if not imgs:
        raise SystemExit(f"ERREUR : aucune image dans {a.covers}")

    sans_id = [i.name for i in imgs if doc_id_depuis_nom(i.name) is None]
    if sans_id:
        raise SystemExit(f"ERREUR : {len(sans_id)} image(s) sans identifiant MNM-XXXXXX (ex. {sans_id[0]}) ; "
                         "les renommer avec renommer_vers_doc_id.py")

    def doc_id_de(img):
        return doc_id_depuis_nom(img.name)

    reserves = []
    if a.test_ids:
        test = {l.strip() for l in Path(a.test_ids).read_text(encoding="utf-8").splitlines() if l.strip()}
        reserves = [i for i in imgs if doc_id_de(i) in test]
        imgs = [i for i in imgs if doc_id_de(i) not in test]
        if not imgs:
            raise SystemExit("ERREUR : toutes les images sont dans le test")
        with open(a.out.rsplit(".", 1)[0] + "_test_reserve.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["document_id", "image_file"])
            w.writerows([[doc_id_de(i), i.name] for i in reserves])

    rng = random.Random(a.seed)
    rng.shuffle(imgs)
    lot_of = {img.name: f"LOT{i // a.taille_lot + 1:02d}" for i, img in enumerate(imgs)}
    lots_double = {x.strip() for x in a.lot_double.split(",") if x.strip()}
    known = set(lot_of.values())
    if not lots_double <= known:
        raise SystemExit(f"ERREUR : lot(s) inconnu(s) {sorted(lots_double - known)} ; lots existants : {sorted(known)}")
    double_set = {n for n, l in lot_of.items() if l in lots_double}
    reste = [n for n, l in lot_of.items() if l not in lots_double]
    if reste and a.double > 0:
        double_set |= set(rng.sample(reste, max(1, round(len(reste) * a.double))))

    rows = []
    for img in imgs:
        lot = lot_of[img.name]
        ann = people[(int(lot[3:]) - 1) % len(people)]
        dbl = img.name in double_set
        ctrl = (ctrl_fixe or rng.choice([p for p in people if p != ann])) if dbl else ""
        doc_id = doc_id_de(img)
        rows.append({"lot_id": lot, "document_id": doc_id, "image_file": img.name, "annotateur": ann,
                     "date_attribution": a.date, "double_annotation": "oui" if dbl else "non",
                     "controleur": ctrl, "statut": "a_annoter", "zones_absentes": "", "nb_corrections": "",
                     "commentaires": ""})
    rows.sort(key=lambda r: (r["lot_id"], r["document_id"]))

    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(rows)

    print(f"{len(rows)} images -> {len({r['lot_id'] for r in rows})} lots | double annotation : {len(double_set)} images "
          f"({100 * len(double_set) / len(rows):.0f} %)")
    for p in people:
        print(f"  {p}: {sum(r['annotateur'] == p for r in rows)} à annoter")
    if ctrl_fixe:
        print(f"  {ctrl_fixe} (contrôleur): {sum(r['controleur'] == ctrl_fixe for r in rows)} pages à annoter en double")
    if reserves:
        print(f"  {len(reserves)} documents du test exclus des lots (réservés à 1.1)")
    print(f"Registre écrit : {a.out}")


if __name__ == "__main__":
    main()
