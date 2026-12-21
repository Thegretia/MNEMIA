"""Contrôle, statistiques et gel des annotations YOLO (sous-axe 1.3, livrables des 18 au 20/12).

  python stats_annotations.py --images IMAGES --labels LABELS --classes classes.txt \
      --version v1 --out DOSSIER_SORTIE

Produit dans DOSSIER_SORTIE (sans identifiant de page ni contenu) :
  annotations_<version>_gel.md     classes, effectifs, distribution des zones, empreinte
  annotations_<version>_stats.json mêmes chiffres en JSON
Refuse de geler s'il reste une erreur (label invalide, deux boîtes pour une classe,
image sans label, label sans image). Les images et les labels restent privés.
"""
import argparse
import hashlib
import json
import statistics as st
import sys
from collections import Counter
from pathlib import Path

EXT = {".png", ".jpg", ".jpeg"}
CLASSES_ATTENDUES = ["theme", "auteurs", "encadrants", "annee"]


def lire(chemin, nb):
    boites, erreurs, vus = [], [], set()
    for n, ligne in enumerate(chemin.read_text(encoding="utf-8").splitlines(), 1):
        if not ligne.strip():
            continue
        try:
            c, *v = ligne.split()
            c = int(c)
            xc, yc, w, h = map(float, v)
            assert len(v) == 4 and 0 <= c < nb, "ligne invalide"
            assert all(0 <= x <= 1 for x in (xc, yc, w, h)) and w > 0 and h > 0, "valeurs hors limites"
            e = 1e-6
            assert xc - w / 2 >= -e and xc + w / 2 <= 1 + e and yc - h / 2 >= -e and yc + h / 2 <= 1 + e, "boîte hors image"
            assert c not in vus, "deux boîtes pour la même classe"
            vus.add(c)
            boites.append((c, xc, yc, w, h))
        except (ValueError, AssertionError) as ex:
            erreurs.append(f"{chemin.name} l.{n} : {ex}")
    return boites, erreurs


def resume(valeurs):
    if not valeurs:
        return None
    return {"min": round(min(valeurs), 3), "moy": round(st.mean(valeurs), 3), "max": round(max(valeurs), 3)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--images", required=True)
    ap.add_argument("--labels", required=True)
    ap.add_argument("--classes", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()

    classes = [l.strip() for l in Path(a.classes).read_text(encoding="utf-8").splitlines() if l.strip()]
    if classes != CLASSES_ATTENDUES:
        sys.exit(f"ERREUR : classes {classes}, attendu {CLASSES_ATTENDUES}")
    imgs = {p.stem for p in Path(a.images).iterdir() if p.suffix.lower() in EXT}
    fichiers = {p.stem: p for p in Path(a.labels).glob("*.txt") if p.name.lower() != "classes.txt"}
    erreurs = [f"{s} : image sans label" for s in sorted(imgs - set(fichiers))]
    erreurs += [f"{s} : label sans image" for s in sorted(set(fichiers) - imgs)]

    par_classe = {c: [] for c in range(len(classes))}
    nb_zones = Counter()
    empreintes = []
    for stem in sorted(set(fichiers) & imgs):
        boites, err = lire(fichiers[stem], len(classes))
        erreurs += err
        nb_zones[len(boites)] += 1
        for c, xc, yc, w, h in boites:
            par_classe[c].append((xc, yc, w, h))
        empreintes.append(f"{hashlib.sha256(fichiers[stem].read_bytes()).hexdigest()}")
    if erreurs:
        print("\n".join(erreurs[:40]))
        sys.exit(f"{len(erreurs)} erreur(s) : gel refusé.")
    if not imgs:
        sys.exit("Aucune image.")

    total = len(imgs)
    empreinte = hashlib.sha256("\n".join(sorted(empreintes)).encode()).hexdigest()
    stats = {
        "version": a.version, "pages": total,
        "pages_sans_zone": nb_zones.get(0, 0),
        "pages_par_nombre_de_zones": {str(k): nb_zones[k] for k in sorted(nb_zones)},
        "classes": {
            classes[c]: {
                "id": c, "boites": len(b), "pages_sans_cette_zone": total - len(b),
                "part_des_pages": round(len(b) / total, 3),
                "largeur": resume([x[2] for x in b]), "hauteur": resume([x[3] for x in b]),
                "centre_x_moyen": round(st.mean(x[0] for x in b), 3) if b else None,
                "centre_y_moyen": round(st.mean(x[1] for x in b), 3) if b else None,
            } for c, b in par_classe.items()},
        "empreinte_annotations": empreinte,
    }
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"annotations_{a.version}_stats.json").write_text(
        json.dumps(stats, indent=2, ensure_ascii=False), encoding="utf-8")
    l = [f"# Annotations {a.version} : gel et distribution", "",
         "Règle d'annotation : guide v1.1 (une boîte au plus par classe et par page).", "",
         "## Dictionnaire de classes (ordre figé)", ""]
    l += [f"- {c} : {n}" for c, n in enumerate(classes)]
    l += ["", f"## Effectifs ({total} pages)", "",
          "| Classe | Boîtes | Pages sans la zone | Part des pages | Largeur moy. | Hauteur moy. |",
          "|---|---|---|---|---|---|"]
    for n, d in stats["classes"].items():
        lm = d["largeur"]["moy"] if d["largeur"] else "-"
        hm = d["hauteur"]["moy"] if d["hauteur"] else "-"
        l.append(f"| {n} | {d['boites']} | {d['pages_sans_cette_zone']} | {d['part_des_pages']:.0%} | {lm} | {hm} |")
    l += ["", "## Pages par nombre de zones annotées", ""]
    l += [f"- {k} zone(s) : {v} page(s)" for k, v in stats["pages_par_nombre_de_zones"].items()]
    l += ["", f"Empreinte SHA-256 des annotations : `{empreinte}`", "",
          "Les images et les labels restent privés ; seule cette empreinte permet de les identifier."]
    (out / f"annotations_{a.version}_gel.md").write_text("\n".join(l) + "\n", encoding="utf-8")
    print("\n".join(l))


if __name__ == "__main__":
    main()
