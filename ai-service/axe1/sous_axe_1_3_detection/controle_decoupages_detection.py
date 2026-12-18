"""Contrôle et gel des découpages du jeu de détection (tâche J3 de DASSI).

Le jeu de détection est le dossier YOLO produit à partir de ``decoupage.json`` :
``images/{train,val}``, ``labels/{train,val}`` et ``data.yaml``. Ce contrôle
vérifie, sans jamais toucher au test scellé :

1. l'absence de recouvrement entre ``train`` et ``val`` ;
2. l'appartenance exacte au développement : aucun document du test, et les
   deux parties égales aux mémoires de l'entraînement et de la validation du
   découpage de classification (même pli de validation) ;
3. l'absence de groupe de doublons à cheval sur ``train`` et ``val`` ;
4. la cohérence image / étiquette, le format des lignes et la règle d'une boîte
   par classe ;
5. la concordance des étiquettes avec ``annotations.json`` ;
6. le contenu de ``data.yaml`` (classes dans l'ordre du contrat, pas de partie test).

Avec ``--figer``, la configuration validée est écrite dans un fichier
d'empreintes. Avec ``--verifier-figee``, l'export courant est comparé à ce
fichier : tout écart (document, étiquette, classes, graines) est signalé.

Usage, depuis ``ai-service/axe1`` (variable MNEMIA_AXE1_DONNEES positionnée) :
    python -m sous_axe_1_3_detection.controle_decoupages_detection --yolo <dossier> [--figer | --verifier-figee]
Code de sortie : 0 si aucune erreur, 1 sinon.
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import ecrire_json, lire_json
from sous_axe_1_1_corpus.controles.verifier_anti_fuite import Rapport
from sous_axe_1_3_detection.donnees_detection import ligne_yolo
from sous_axe_1_3_detection.format_yolo.regles_boites import nom_canonique

MOTIF_DOC_ID = re.compile(r"MNM-[0-9]{6}")
PARTIES = ("train", "val")
EXTENSIONS_IMAGE = {".png", ".jpg", ".jpeg"}
PREFIXE_FOND = "bg_"
TOLERANCE_COORDONNEES = 2e-3
FICHIER_FIGE = RACINE_AXE1 / "resultats" / "1_3_detection" / "configuration_detection_figee.json"


def _apercu(identifiants: Iterable[str], n: int = 5) -> str:
    liste = sorted(identifiants)
    return ", ".join(liste[:n]) + (f" (+{len(liste) - n})" if len(liste) > n else "")


@dataclass
class ExportYolo:
    """Contenu lu d'un dossier YOLO : identifiants par partie et lignes d'étiquettes."""

    images: dict[str, set[str]] = field(default_factory=dict)
    etiquettes: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    fonds: dict[str, set[str]] = field(default_factory=dict)
    data_yaml: dict[str, Any] = field(default_factory=dict)


def _normaliser_data_yaml(contenu: Mapping[str, Any]) -> dict[str, Any]:
    """Retire le chemin absolu, propre à chaque machine, et ramène les noms de classes à leur forme canonique
    avant comparaison ou empreinte (``THEME`` et ``titre`` donnent la même empreinte)."""
    normalise = {k: v for k, v in contenu.items() if k != "path"}
    noms = normalise.get("names")
    if isinstance(noms, dict):
        normalise["names"] = {int(k): nom_canonique(str(v)) for k, v in noms.items()}
    elif isinstance(noms, list):
        normalise["names"] = {i: nom_canonique(str(v)) for i, v in enumerate(noms)}
    return normalise


def lire_export(dossier: Path) -> ExportYolo:
    """Lit les noms d'images, les étiquettes et ``data.yaml`` ; les fonds (``bg_``) sont comptés à part."""
    export = ExportYolo()
    for partie in PARTIES:
        export.images[partie] = set()
        export.etiquettes[partie] = {}
        export.fonds[partie] = set()
        dossier_images = dossier / "images" / partie
        dossier_etiquettes = dossier / "labels" / partie
        if dossier_images.is_dir():
            for chemin in sorted(dossier_images.iterdir()):
                if chemin.suffix.lower() not in EXTENSIONS_IMAGE:
                    continue
                cible = export.fonds[partie] if chemin.stem.startswith(PREFIXE_FOND) else export.images[partie]
                cible.add(chemin.stem)
        if dossier_etiquettes.is_dir():
            for chemin in sorted(dossier_etiquettes.glob("*.txt")):
                lignes = [ligne for ligne in chemin.read_text(encoding="utf-8").splitlines() if ligne.strip()]
                export.etiquettes[partie][chemin.stem] = lignes
    fichier_yaml = dossier / "data.yaml"
    if fichier_yaml.is_file():
        export.data_yaml = dict(yaml.safe_load(fichier_yaml.read_text(encoding="utf-8")) or {})
    return export


def verifier_appartenance(
    export: ExportYolo,
    decoupage: Mapping[str, Any],
    memoires_developpement: set[str],
    ids_test: set[str],
    rapport: Rapport,
) -> None:
    """Parties disjointes, incluses dans le développement, égales aux mémoires de l'entraînement et de la validation."""
    entrainement, validation = export.images["train"], export.images["val"]
    commun = entrainement & validation
    if commun:
        rapport.erreurs.append(f"train et val partagent {len(commun)} document(s) : {_apercu(commun)}")
    dans_test = (entrainement | validation) & ids_test
    if dans_test:
        rapport.erreurs.append(f"{len(dans_test)} document(s) du test dans le jeu de détection : {_apercu(dans_test)}")
    hors_developpement = (entrainement | validation) - set(decoupage["developpement"]) - ids_test
    if hors_developpement:
        rapport.erreurs.append(f"{len(hors_developpement)} document(s) hors du développement : {_apercu(hors_developpement)}")
    attendus = {
        "train": memoires_developpement & set(decoupage["entrainement"]),
        "val": memoires_developpement & set(decoupage["validation"]),
    }
    for partie, attendu in attendus.items():
        present = export.images[partie]
        en_trop, manquants = present - attendu, attendu - present
        if en_trop:
            rapport.erreurs.append(f"{partie} : {len(en_trop)} document(s) absent(s) du découpage attendu : {_apercu(en_trop)}")
        if manquants:
            rapport.erreurs.append(f"{partie} : {len(manquants)} mémoire(s) du découpage sans image exportée : {_apercu(manquants)}")
    for partie in PARTIES:
        identifiants_fonds = {i for nom in export.fonds[partie] for i in MOTIF_DOC_ID.findall(nom)}
        if identifiants_fonds & (ids_test | set(decoupage["validation"])):
            rapport.erreurs.append(f"{partie} : un fond « bg_ » porte l'identifiant d'un document du test ou de la validation")
    if export.fonds["val"]:
        rapport.erreurs.append(f"val contient {len(export.fonds['val'])} fond(s) « bg_ » : les fonds ne servent qu'à l'entraînement")
    rapport.mesures["images_train"] = len(entrainement)
    rapport.mesures["images_val"] = len(validation)
    rapport.mesures["fonds_train"] = len(export.fonds["train"])


def verifier_groupes_detection(export: ExportYolo, groupes: Mapping[str, str], rapport: Rapport) -> None:
    """Un groupe de doublons ne doit pas être réparti entre train et val."""
    cotes: dict[str, set[str]] = defaultdict(set)
    for partie in PARTIES:
        for doc_id in export.images[partie]:
            cotes[groupes.get(doc_id, doc_id)].add(partie)
    a_cheval = sorted(g for g, parties in cotes.items() if len(parties) > 1)
    if a_cheval:
        rapport.erreurs.append(f"{len(a_cheval)} groupe(s) de doublons à cheval sur train et val : {_apercu(a_cheval)}")


def _analyser_ligne(ligne: str) -> tuple[int, list[float]] | None:
    morceaux = ligne.split()
    if len(morceaux) != 5:
        return None
    try:
        classe = int(morceaux[0])
        valeurs = [float(m) for m in morceaux[1:]]
    except ValueError:
        return None
    return classe, valeurs


def verifier_etiquettes(export: ExportYolo, annotations: Mapping[str, Mapping[str, Any]], rapport: Rapport) -> None:
    """Image et étiquette en vis-à-vis, lignes valides, une boîte par classe, concordance avec ``annotations.json``."""
    for partie in PARTIES:
        sans_etiquette = export.images[partie] - set(export.etiquettes[partie])
        etiquettes_orphelines = {nom for nom in export.etiquettes[partie] if not nom.startswith(PREFIXE_FOND)} - export.images[partie]
        if sans_etiquette:
            rapport.erreurs.append(f"{partie} : {len(sans_etiquette)} image(s) sans étiquette : {_apercu(sans_etiquette)}")
        if etiquettes_orphelines:
            rapport.erreurs.append(f"{partie} : {len(etiquettes_orphelines)} étiquette(s) sans image : {_apercu(etiquettes_orphelines)}")
    invalides: list[str] = []
    classes_repetees: list[str] = []
    discordances: list[str] = []
    for partie in PARTIES:
        for doc_id in sorted(export.images[partie] & set(export.etiquettes[partie])):
            lignes = export.etiquettes[partie][doc_id]
            analysees = [_analyser_ligne(ligne) for ligne in lignes]
            valides = [a for a in analysees if a is not None and 0 <= a[0] < len(CLASSES_ZONES)]
            hors_bornes = [a for a in valides if any(not 0.0 <= v <= 1.0 for v in a[1]) or a[1][2] <= 0 or a[1][3] <= 0]
            if len(valides) != len(lignes) or hors_bornes:
                invalides.append(doc_id)
                continue
            classes = [a[0] for a in valides]
            if len(set(classes)) != len(classes):
                classes_repetees.append(doc_id)
            annotation = annotations.get(doc_id)
            if annotation is None:
                continue
            attendues = {
                CLASSES_ZONES.index(b["classe"]): _analyser_ligne(ligne_yolo(b, annotation["largeur"], annotation["hauteur"]))
                for b in annotation["boites"]
            }
            lues = {a[0]: a for a in valides}
            ecart = set(attendues) != set(lues) or any(
                abs(x - y) > TOLERANCE_COORDONNEES
                for classe, attendue in attendues.items()
                if attendue is not None and classe in lues
                for x, y in zip(attendue[1], lues[classe][1], strict=True)
            )
            if ecart:
                discordances.append(doc_id)
    if invalides:
        rapport.erreurs.append(f"{len(invalides)} étiquette(s) invalide(s) (format, classe ou bornes) : {_apercu(invalides)}")
    if classes_repetees:
        rapport.erreurs.append(f"{len(classes_repetees)} étiquette(s) avec plusieurs boîtes pour une classe : {_apercu(classes_repetees)}")
    if discordances:
        rapport.erreurs.append(f"{len(discordances)} étiquette(s) différente(s) de annotations.json : {_apercu(discordances)}")
    rapport.mesures["etiquettes_controlees"] = sum(len(export.images[p]) for p in PARTIES)


def verifier_data_yaml(export: ExportYolo, rapport: Rapport) -> None:
    """Classes dans l'ordre du contrat, parties ``images/train`` et ``images/val``, aucune partie de test.

    Les noms sont comparés sous leur forme canonique (``format_yolo/regles_boites.nom_canonique``) : ``THEME``
    (``donnees_detection``) et ``titre`` (``yolo/contract_to_yolo``) désignent la même classe 0."""
    contenu = export.data_yaml
    if not contenu:
        rapport.erreurs.append("data.yaml absent ou vide")
        return
    noms = contenu.get("names")
    liste = [noms[k] for k in sorted(noms)] if isinstance(noms, dict) else list(noms or [])
    if [nom_canonique(str(n)) for n in liste] != [nom_canonique(n) for n in CLASSES_ZONES]:
        rapport.erreurs.append(f"data.yaml : classes {liste} différentes du contrat {CLASSES_ZONES}")
    if contenu.get("train") != "images/train" or contenu.get("val") != "images/val":
        rapport.erreurs.append("data.yaml : les parties doivent être images/train et images/val")
    if "test" in contenu:
        rapport.erreurs.append("data.yaml déclare une partie test : le test scellé ne doit jamais figurer dans un jeu d'entraînement")


def empreinte_liste(identifiants: Sequence[str]) -> str:
    return hashlib.sha256("\n".join(sorted(identifiants)).encode("utf-8")).hexdigest()


def empreinte_etiquettes(etiquettes: Mapping[str, Sequence[str]], identifiants: Sequence[str]) -> str:
    """Empreinte du contenu des étiquettes des documents donnés, indépendante de l'ordre."""
    flux = hashlib.sha256()
    for doc_id in sorted(identifiants):
        flux.update(f"{doc_id}\n".encode())
        flux.update(("\n".join(etiquettes.get(doc_id, [])) + "\n").encode())
    return flux.hexdigest()


def configuration_a_figer(export: ExportYolo, decoupage: Mapping[str, Any], config: Configuration) -> dict[str, Any]:
    """Description reproductible du jeu de détection : effectifs, empreintes, pli de validation, hyperparamètres de la configuration."""
    detection = config.section("detection")
    figee: dict[str, Any] = {
        "pli_validation": decoupage.get("validation_pli", 0),
        "graine_decoupage": decoupage["graine"],
        "classes": CLASSES_ZONES,
        "parties": {},
        "data_yaml_sha256": hashlib.sha256(
            yaml.safe_dump(_normaliser_data_yaml(export.data_yaml), sort_keys=True).encode("utf-8")
        ).hexdigest(),
        "entrainement_yolo": {
            "taille_image": detection["taille_image_yolo"],
            "epoques": detection["epoques_yolo"],
            "graines": detection["graines_yolo"],
            "seuil_iou": detection["seuil_iou"],
        },
    }
    for partie in PARTIES:
        identifiants = sorted(export.images[partie])
        figee["parties"][partie] = {
            "documents": len(identifiants),
            "fonds": len(export.fonds[partie]),
            "sha256_identifiants": empreinte_liste(identifiants),
            "sha256_etiquettes": empreinte_etiquettes(export.etiquettes[partie], identifiants),
        }
    return figee


def comparer_a_la_figee(courante: Mapping[str, Any], figee: Mapping[str, Any], rapport: Rapport) -> None:
    """Signale chaque écart entre la configuration courante et le fichier de référence gelé."""
    for cle in ("pli_validation", "graine_decoupage", "classes", "data_yaml_sha256", "entrainement_yolo"):
        if courante.get(cle) != figee.get(cle):
            rapport.erreurs.append(f"écart avec la configuration figée : {cle}")
    for partie in PARTIES:
        actuelle, gelee = courante["parties"][partie], figee.get("parties", {}).get(partie, {})
        for cle in ("documents", "fonds", "sha256_identifiants", "sha256_etiquettes"):
            if actuelle[cle] != gelee.get(cle):
                rapport.erreurs.append(f"écart avec la configuration figée : {partie}, {cle}")


def controler(dossier_yolo: Path, config: Configuration) -> tuple[Rapport, ExportYolo, dict[str, Any]]:
    """Enchaîne tous les contrôles sur un dossier YOLO ; les identifiants du test sont déduits sans ouvrir l'archive."""
    rapport = Rapport()
    decoupage = lire_json(config.chemin("decoupages") / "decoupage.json")
    groupes: dict[str, str] = lire_json(config.chemin("doublons"))["groupes"]
    ids_test = set(groupes) - set(decoupage["developpement"])
    annotations = {a["doc_id"]: a for a in lire_json(config.chemin("annotations"), schema="annotations")["annotations"]}
    memoires = {i for i, a in annotations.items() if a["label"] == "memoire" and i in set(decoupage["developpement"])}
    export = lire_export(dossier_yolo)
    verifier_appartenance(export, decoupage, memoires, ids_test, rapport)
    verifier_groupes_detection(export, groupes, rapport)
    verifier_etiquettes(export, annotations, rapport)
    verifier_data_yaml(export, rapport)
    return rapport, export, decoupage


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--yolo", type=Path, help="dossier du jeu YOLO (défaut : chemin « yolo » de la configuration)")
    analyseur.add_argument("--figee", type=Path, default=FICHIER_FIGE, help="fichier de configuration figée")
    analyseur.add_argument("--sortie", type=Path, help="rapport JSON")
    groupe = analyseur.add_mutually_exclusive_group()
    groupe.add_argument("--figer", action="store_true", help="écrire la configuration figée si le contrôle est valide")
    groupe.add_argument("--verifier-figee", action="store_true", help="comparer l'export à la configuration figée")
    arguments = analyseur.parse_args(argv)
    config = charger_configuration()
    rapport, export, decoupage = controler(arguments.yolo or config.chemin("yolo"), config)
    courante = configuration_a_figer(export, decoupage, config)
    if arguments.verifier_figee:
        if not arguments.figee.is_file():
            rapport.erreurs.append(f"configuration figée absente : {arguments.figee}")
        else:
            comparer_a_la_figee(courante, lire_json(arguments.figee), rapport)
    if arguments.figer and not rapport.erreurs:
        ecrire_json(arguments.figee, courante)
    resume = {"verdict": rapport.verdict, "erreurs": rapport.erreurs, "avertissements": rapport.avertissements, "mesures": rapport.mesures}
    if arguments.sortie:
        ecrire_json(arguments.sortie, resume)
    print(f"Verdict : {rapport.verdict}")
    for ligne in rapport.erreurs:
        print(f"  ERREUR : {ligne}")
    for ligne in rapport.avertissements:
        print(f"  avertissement : {ligne}")
    print(f"  mesures : {rapport.mesures}")
    return 0 if not rapport.erreurs else 1


if __name__ == "__main__":
    sys.exit(main())
