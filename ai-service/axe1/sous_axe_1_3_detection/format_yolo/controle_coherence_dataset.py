"""Contrôle de cohérence images / labels du dataset YOLO (sous-axe 1.3, tâche J3 de MENEHENOUE Cyrielle).

Complète ``verifier_export.py`` sans refaire ses contrôles : les règles de coordonnées viennent de
``regles_boites.verifier_fichier`` (protocole v1.1, source unique). Ce module ajoute :

- l'appariement image / label par split, et les fichiers présents dans deux splits (fuite) ;
- la lisibilité des images, leurs dimensions et leur orientation (page de référence 1240 x 1754) ;
- l'accord avec ``documents.json`` : identifiant connu, page « autre » avec un .txt vide.


"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

from PIL import Image

from commun.fichiers_json import ecrire_json, lire_json
from sous_axe_1_3_detection.format_yolo.regles_boites import CLASSES, HAUTEUR_REF, LARGEUR_REF, verifier_fichier

EXTENSIONS_IMAGE = {".png", ".jpg", ".jpeg"}
RE_IDENTIFIANT = re.compile(r"^MNM-[0-9]{6}(_p[0-9]+)?$")
TOLERANCE_RATIO = 0.01


def _decouper(racine: Path, extensions: set[str] | None) -> dict[tuple[str, str], Path]:
    """Fichiers de ``racine`` indexés par (split, nom sans extension). Le split est le premier sous-dossier."""
    trouves: dict[tuple[str, str], Path] = {}
    for chemin in sorted(racine.rglob("*")):
        if not chemin.is_file() or chemin.name == "classes.txt" or chemin.name.startswith("."):
            continue
        if extensions is None and chemin.suffix != ".txt":
            continue
        if extensions is not None and chemin.suffix.lower() not in extensions:
            continue
        relatif = chemin.relative_to(racine)
        split = relatif.parts[0] if len(relatif.parts) > 1 else ""
        trouves[(split, chemin.stem)] = chemin
    return trouves


def _etiquette(cle: tuple[str, str]) -> str:
    return f"{cle[0]}/{cle[1]}" if cle[0] else cle[1]


def _labels_documents(chemin: Path) -> dict[str, str]:
    donnees = lire_json(chemin)
    return {d["doc_id"]: d.get("label", "") for d in donnees["documents"]}


def controler(images: Path, labels: Path, documents: Path | None = None) -> dict[str, Any]:
    """Renvoie le bilan : compteurs, erreurs bloquantes et avertissements."""
    erreurs: dict[str, list[str]] = defaultdict(list)
    avertissements: dict[str, list[str]] = defaultdict(list)
    fichiers_images = _decouper(images, EXTENSIONS_IMAGE)
    fichiers_labels = _decouper(labels, None)

    for cle in sorted(set(fichiers_images) - set(fichiers_labels)):
        erreurs["image_sans_label"].append(_etiquette(cle))
    for cle in sorted(set(fichiers_labels) - set(fichiers_images)):
        erreurs["label_sans_image"].append(_etiquette(cle))

    par_nom = defaultdict(set)
    for split, nom in fichiers_images:
        par_nom[nom].add(split)
    for nom, splits in sorted(par_nom.items()):
        if len(splits) > 1:
            erreurs["fuite_entre_splits"].append(f"{nom} : {sorted(splits)}")

    etiquettes_documents = _labels_documents(documents) if documents else {}
    dimensions: Counter[str] = Counter()
    orientations: Counter[str] = Counter()
    boites: Counter[str] = Counter()
    par_split: Counter[str] = Counter()

    for cle, chemin in sorted(fichiers_images.items()):
        split, nom = cle
        par_split[split or "(aucun)"] += 1
        if not RE_IDENTIFIANT.match(nom):
            erreurs["identifiant_hors_convention"].append(_etiquette(cle))
        elif etiquettes_documents and nom.split("_p")[0] not in etiquettes_documents:
            erreurs["identifiant_absent_de_documents_json"].append(_etiquette(cle))
        try:
            with Image.open(chemin) as image:
                largeur, hauteur = image.size
        except Exception as exc:
            erreurs["image_illisible"].append(f"{_etiquette(cle)} : {type(exc).__name__}")
            continue
        dimensions[f"{largeur}x{hauteur}"] += 1
        orientations["portrait" if hauteur >= largeur else "paysage"] += 1
        if hauteur < largeur:
            erreurs["page_paysage"].append(f"{_etiquette(cle)} : {largeur}x{hauteur}")
        elif abs(largeur / hauteur - LARGEUR_REF / HAUTEUR_REF) > TOLERANCE_RATIO:
            avertissements["proportions_differentes_de_la_reference"].append(f"{_etiquette(cle)} : {largeur}x{hauteur}")

    for cle, chemin in sorted(fichiers_labels.items()):
        lignes = chemin.read_text(encoding="utf-8").splitlines()
        erreurs_fichier = verifier_fichier(lignes)
        if erreurs_fichier:
            erreurs["regle_boites"].extend(f"{_etiquette(cle)} {e}" for e in erreurs_fichier)
        lignes_utiles = [ligne for ligne in lignes if ligne.strip()]
        nom = cle[1].split("_p")[0]
        if not lignes_utiles and etiquettes_documents.get(nom) == "memoire":
            erreurs["memoire_avec_label_vide"].append(_etiquette(cle))
        if lignes_utiles and etiquettes_documents.get(nom) == "autre":
            erreurs["autre_avec_boites"].append(_etiquette(cle))
        for ligne in lignes_utiles:
            premier = ligne.split()[0]
            if premier.isdecimal() and int(premier) < len(CLASSES):
                boites[CLASSES[int(premier)]] += 1
        if lignes_utiles and len({ligne.split()[0] for ligne in lignes_utiles}) < len(CLASSES):
            avertissements["zone_absente"].append(_etiquette(cle))

    nb_erreurs = sum(len(v) for v in erreurs.values())
    return {
        "images": len(fichiers_images),
        "labels": len(fichiers_labels),
        "images_par_split": dict(par_split),
        "dimensions": dict(dimensions),
        "orientations": dict(orientations),
        "boites_par_classe": {nom: boites[nom] for nom in CLASSES},
        "erreurs": {k: v for k, v in erreurs.items()},
        "avertissements": {k: v for k, v in avertissements.items()},
        "nb_erreurs": nb_erreurs,
        "statut": "conforme" if nb_erreurs == 0 else "a_corriger",
    }


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description=__doc__.split("\n")[0] if __doc__ else None)
    parseur.add_argument("--images", type=Path, required=True)
    parseur.add_argument("--labels", type=Path, required=True)
    parseur.add_argument("--documents", type=Path, help="documents.json du corpus synthétique")
    parseur.add_argument("--sortie", type=Path, help="fichier JSON du bilan")
    args = parseur.parse_args(argv)
    bilan = controler(args.images, args.labels, args.documents)
    if args.sortie:
        ecrire_json(args.sortie, bilan)
    print(f"Images : {bilan['images']} | Labels : {bilan['labels']} | Statut : {bilan['statut']}")
    print("Dimensions :", bilan["dimensions"])
    print("Boîtes par classe :", bilan["boites_par_classe"])
    for titre, groupe in (("Erreurs", bilan["erreurs"]), ("Avertissements", bilan["avertissements"])):
        for nom, details in groupe.items():
            print(f"{titre} - {nom} ({len(details)}) : " + " ; ".join(details[:5]) + (" ..." if len(details) > 5 else ""))
    return 0 if bilan["nb_erreurs"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
