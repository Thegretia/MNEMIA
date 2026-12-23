"""Statistiques et gel d'un jeu d'annotations YOLO (tâche 1.3 de TCHAKOENG FRANKY, livrables des 18 au 20/12).

Contrôle chaque fichier d'étiquettes avec les règles communes (``regles_boites``), compte les boîtes par classe et
calcule une empreinte SHA-256 de l'ensemble des étiquettes. Les images et les étiquettes restent privées : seuls
les agrégats et l'empreinte sont écrits, sans identifiant de page. Le gel est refusé s'il reste une erreur
(étiquette invalide, deux boîtes pour une classe, image sans étiquette, étiquette sans image).

Usage, depuis ``ai-service/axe1`` :
    python -m sous_axe_1_3_detection.format_yolo.stats_annotations --images IMAGES --labels LABELS --version v1 --out SORTIE
"""

from __future__ import annotations

import argparse
import hashlib
from collections import Counter
from pathlib import Path
from statistics import mean
from typing import Any

from commun.fichiers_json import ecrire_json
from sous_axe_1_3_detection.format_yolo.regles_boites import CLASSES, verifier_fichier

EXTENSIONS = {".png", ".jpg", ".jpeg"}
Boite = tuple[float, float, float, float]


class GelRefuse(ValueError):
    """Le jeu contient au moins une erreur ; ``erreurs`` les liste."""

    def __init__(self, erreurs: list[str]) -> None:
        super().__init__(f"{len(erreurs)} erreur(s) : gel refusé")
        self.erreurs = erreurs


def etendue(valeurs: list[float]) -> dict[str, float] | None:
    if not valeurs:
        return None
    return {"min": round(min(valeurs), 3), "moy": round(mean(valeurs), 3), "max": round(max(valeurs), 3)}


def lire_boites(lignes: list[str]) -> list[tuple[int, Boite]]:
    boites = []
    for ligne in lignes:
        if ligne.strip():
            classe, xc, yc, w, h = ligne.split()
            boites.append((int(classe), (float(xc), float(yc), float(w), float(h))))
    return boites


def statistiques(images: Path, labels: Path, version: str) -> dict[str, Any]:
    """Agrégats du jeu ; lève ``GelRefuse`` à la première série d'erreurs."""
    noms_images = {p.stem for p in images.iterdir() if p.suffix.lower() in EXTENSIONS}
    fichiers = {p.stem: p for p in labels.glob("*.txt") if p.name.lower() != "classes.txt"}
    erreurs = [f"{nom} : image sans étiquette" for nom in sorted(noms_images - set(fichiers))]
    erreurs += [f"{nom} : étiquette sans image" for nom in sorted(set(fichiers) - noms_images)]
    par_classe: dict[int, list[Boite]] = {i: [] for i in range(len(CLASSES))}
    par_nombre: Counter[int] = Counter()
    empreintes = []
    for nom in sorted(set(fichiers) & noms_images):
        lignes = fichiers[nom].read_text(encoding="utf-8").splitlines()
        problemes = verifier_fichier(lignes)
        if problemes:
            erreurs += [f"{nom} : {p}" for p in problemes]
            continue
        boites = lire_boites(lignes)
        par_nombre[len(boites)] += 1
        for classe, boite in boites:
            par_classe[classe].append(boite)
        empreintes.append(hashlib.sha256(fichiers[nom].read_bytes()).hexdigest())
    if not noms_images:
        erreurs.append("aucune image")
    if erreurs:
        raise GelRefuse(erreurs)
    total = len(noms_images)
    return {
        "version": version,
        "pages": total,
        "pages_sans_zone": par_nombre.get(0, 0),
        "pages_par_nombre_de_zones": {str(k): par_nombre[k] for k in sorted(par_nombre)},
        "classes": {
            CLASSES[i]: {
                "id": i,
                "boites": len(b),
                "pages_sans_cette_zone": total - len(b),
                "part_des_pages": round(len(b) / total, 3),
                "largeur": etendue([x[2] for x in b]),
                "hauteur": etendue([x[3] for x in b]),
                "centre_x_moyen": round(mean(x[0] for x in b), 3) if b else None,
                "centre_y_moyen": round(mean(x[1] for x in b), 3) if b else None,
            }
            for i, b in par_classe.items()
        },
        "empreinte_annotations": hashlib.sha256("\n".join(sorted(empreintes)).encode()).hexdigest(),
    }


def fiche_gel(stats: dict[str, Any]) -> str:
    lignes = [f"# Annotations {stats['version']} : gel et distribution", ""]
    lignes += ["Règle d'annotation : guide v1.1 (une boîte au plus par classe et par page).", ""]
    lignes += ["## Dictionnaire de classes (ordre figé)", "", *(f"- {i} : {nom}" for i, nom in enumerate(CLASSES)), ""]
    lignes += [f"## Effectifs ({stats['pages']} pages)", ""]
    lignes += ["| Classe | Boîtes | Pages sans la zone | Part des pages | Largeur moy. | Hauteur moy. |", "|---|---|---|---|---|---|"]
    for nom, d in stats["classes"].items():
        largeur = str(d["largeur"]["moy"]).replace(".", ",") if d["largeur"] else "-"
        hauteur = str(d["hauteur"]["moy"]).replace(".", ",") if d["hauteur"] else "-"
        part = f"{d['part_des_pages']:.1%}".replace(".", ",")
        lignes.append(f"| {nom} | {d['boites']} | {d['pages_sans_cette_zone']} | {part} | {largeur} | {hauteur} |")
    lignes += ["", "## Pages par nombre de zones annotées", ""]
    lignes += [f"- {k} zone(s) : {v} page(s)" for k, v in stats["pages_par_nombre_de_zones"].items()]
    lignes += ["", f"Empreinte SHA-256 des annotations : `{stats['empreinte_annotations']}`", ""]
    lignes += ["Les images et les étiquettes restent privées ; seule cette empreinte permet de les identifier.", ""]
    return "\n".join(lignes)


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for option in ("--images", "--labels", "--out"):
        analyseur.add_argument(option, type=Path, required=True)
    analyseur.add_argument("--version", required=True)
    a = analyseur.parse_args(argv)
    try:
        stats = statistiques(a.images, a.labels, a.version)
    except GelRefuse as refus:
        # Ces messages portent des noms de pages : ils restent à l'écran, rien n'est écrit.
        print("\n".join([*refus.erreurs[:40], str(refus)]))
        return 1
    a.out.mkdir(parents=True, exist_ok=True)
    ecrire_json(a.out / f"annotations_{a.version}_stats.json", stats)
    (a.out / f"annotations_{a.version}_gel.md").write_text(fiche_gel(stats), encoding="utf-8")
    print(f"{stats['pages']} pages gelées, empreinte {stats['empreinte_annotations'][:12]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
