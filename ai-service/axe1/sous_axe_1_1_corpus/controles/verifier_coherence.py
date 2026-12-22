"""Contrôles de cohérence des doc_id et inventaire final (tâches de HALIMATOU, jours 3 à 5).

Trois commandes, lancées depuis ``ai-service/axe1`` :

- ``detection`` : dataset YOLO (images, labels, doc_id, boîtes), sans fichier manquant ni orphelin ;
- ``extraction`` : extraction.json et catalogue.csv rattachés aux bons doc_id, sans orphelin ;
- ``inventaire`` : présence des artefacts attendus, taille et SHA-256 de chacun.

Chaque commande écrit un rapport JSON et sort avec le code 0 (aucune erreur) ou 1 (au moins une erreur).
Les avertissements ne bloquent pas la recette.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path
from typing import Any

from commun.hachage import ecrire_sha256sums, sha256_fichier

DOC_ID_RE = r"^MNM-[0-9]{6}$"
COLONNES_CATALOGUE = ["doc_id", "theme", "auteurs", "encadrants", "annee", "resume", "type_pdf", "source_extraction"]
EXTENSIONS_IMAGE = {".png", ".jpg", ".jpeg"}
NB_CLASSES = 4
SEPARATEUR_PERSONNES = " ; "


class Rapport:
    def __init__(self, nom: str) -> None:
        self.nom = nom
        self.erreurs: list[dict[str, str]] = []
        self.avertissements: list[dict[str, str]] = []
        self.compteurs: dict[str, int] = {}

    def erreur(self, code: str, doc_id: str, message: str) -> None:
        self.erreurs.append({"code": code, "doc_id": doc_id, "message": message})

    def avert(self, code: str, doc_id: str, message: str) -> None:
        self.avertissements.append({"code": code, "doc_id": doc_id, "message": message})

    @property
    def valide(self) -> bool:
        return not self.erreurs

    def en_dict(self) -> dict[str, Any]:
        return {
            "controle": self.nom,
            "valide": self.valide,
            "compteurs": self.compteurs,
            "erreurs": self.erreurs,
            "avertissements": self.avertissements,
        }


# --- Lecture des références ---------------------------------------------------------------------------
def ids_reference(chemin: Path) -> set[str]:
    """Liste des doc_id du manifeste (documents.json ou CSV avec une colonne doc_id/document_id)."""
    if chemin.suffix.lower() == ".json":
        donnees = json.loads(chemin.read_text(encoding="utf-8"))
        documents = donnees["documents"] if isinstance(donnees, dict) else donnees
        return {d.get("doc_id") or d["document_id"] for d in documents}
    with chemin.open(encoding="utf-8-sig", newline="") as f:
        lignes = list(csv.DictReader(f))
    return {(ligne.get("doc_id") or ligne["document_id"]).strip() for ligne in lignes}


def _doublons(identifiants: list[str]) -> list[str]:
    return sorted(i for i, n in Counter(identifiants).items() if n > 1)


# --- 1. Dataset de détection --------------------------------------------------------------------------
def _image_lisible(chemin: Path) -> bool:
    if chemin.stat().st_size == 0:
        return False
    try:
        from PIL import Image

        with Image.open(chemin) as image:
            image.verify()
        return True
    except ImportError:
        return True
    except Exception:
        return False


def _verifier_label(chemin: Path, doc_id: str, rapport: Rapport) -> None:
    lignes = [ligne for ligne in chemin.read_text(encoding="utf-8").splitlines() if ligne.strip()]
    if not lignes:
        rapport.avert("label_vide", doc_id, f"{chemin.name} ne contient aucune boîte")
    for numero, ligne in enumerate(lignes, start=1):
        morceaux = ligne.split()
        try:
            classe = int(morceaux[0])
            cx, cy, largeur, hauteur = (float(v) for v in morceaux[1:])
            if len(morceaux) != 5:
                raise ValueError
        except (ValueError, IndexError):
            rapport.erreur("label_format", doc_id, f"{chemin.name} ligne {numero} : cinq valeurs attendues")
            continue
        if not 0 <= classe < NB_CLASSES:
            rapport.erreur("classe_inconnue", doc_id, f"{chemin.name} ligne {numero} : classe {classe}")
        if not all(0.0 <= v <= 1.0 for v in (cx, cy, largeur, hauteur)):
            rapport.erreur("boite_hors_page", doc_id, f"{chemin.name} ligne {numero} : valeur hors de [0, 1]")
        elif largeur <= 0 or hauteur <= 0:
            rapport.erreur("boite_vide", doc_id, f"{chemin.name} ligne {numero} : largeur ou hauteur nulle")


def controler_detection(dataset: Path, reference: set[str] | None = None, regex: str = DOC_ID_RE) -> Rapport:
    """Contrôle un dataset ``images/<split>/`` + ``labels/<split>/`` au format YOLO."""
    rapport = Rapport("detection")
    motif = re.compile(regex)
    splits_par_id: dict[str, set[str]] = {}
    nb_images = nb_labels = 0
    racine_images = dataset / "images"
    sous_dossiers = sorted(p for p in racine_images.glob("*") if p.is_dir()) if racine_images.is_dir() else []
    a_plat = racine_images.is_dir() and any(p.suffix.lower() in EXTENSIONS_IMAGE for p in racine_images.iterdir())
    # Deux dispositions : images/<split>/ + labels/<split>/, ou images/ + labels/ sans split (lot témoin).
    dossiers = [racine_images] if a_plat else sous_dossiers
    if not dossiers:
        rapport.erreur("dataset_absent", "", f"aucune image dans {racine_images}")
    for dossier_images in dossiers:
        split = "(sans split)" if a_plat else dossier_images.name
        dossier_labels = dataset / "labels" if a_plat else dataset / "labels" / split
        images = {p.stem: p for p in dossier_images.iterdir() if p.suffix.lower() in EXTENSIONS_IMAGE}
        labels = {p.stem: p for p in dossier_labels.glob("*.txt")} if dossier_labels.is_dir() else {}
        if not dossier_labels.is_dir():
            rapport.erreur("labels_absents", "", f"dossier labels manquant pour {split}")
        nb_images += len(images)
        nb_labels += len(labels)
        for doc_id in _doublons([p.stem for p in dossier_images.iterdir() if p.suffix.lower() in EXTENSIONS_IMAGE]):
            rapport.erreur("image_en_double", doc_id, f"plusieurs images pour {doc_id} dans {split}")
        for doc_id, image in sorted(images.items()):
            splits_par_id.setdefault(doc_id, set()).add(split)
            if not motif.match(doc_id):
                rapport.erreur("doc_id_invalide", doc_id, f"{image.name} ne suit pas {regex}")
            if reference is not None and doc_id not in reference:
                rapport.erreur("hors_manifeste", doc_id, f"{doc_id} absent du manifeste")
            if not _image_lisible(image):
                rapport.erreur("image_illisible", doc_id, f"{image.name} vide ou illisible")
            if doc_id not in labels:
                rapport.erreur("label_manquant", doc_id, f"pas de label pour {image.name} dans {split}")
            else:
                _verifier_label(labels[doc_id], doc_id, rapport)
        for doc_id in sorted(set(labels) - set(images)):
            rapport.erreur("label_orphelin", doc_id, f"label sans image dans {split}")
    for doc_id, splits in sorted(splits_par_id.items()):
        if len(splits) > 1:
            rapport.erreur("fuite_entre_splits", doc_id, f"{doc_id} présent dans {sorted(splits)}")
    if reference is not None:
        for doc_id in sorted(reference - set(splits_par_id)):
            rapport.avert("pas_dans_dataset", doc_id, "document du manifeste sans image de détection")
    rapport.compteurs = {"images": nb_images, "labels": nb_labels, "doc_id_distincts": len(splits_par_id)}
    return rapport


# --- 2. Extraction et catalogue -----------------------------------------------------------------------
def _texte_champ(champ: Any) -> str:
    valeur = champ.get("valeur") if isinstance(champ, dict) else champ
    if valeur is None:
        return ""
    if isinstance(valeur, list):
        return SEPARATEUR_PERSONNES.join(str(v) for v in valeur)
    return str(valeur)


def controler_extraction(extraction: Path, catalogue: Path, reference: set[str] | None = None, regex: str = DOC_ID_RE) -> Rapport:
    """Chaque document extrait a une ligne de catalogue identique, et inversement."""
    rapport = Rapport("extraction")
    motif = re.compile(regex)
    documents = json.loads(extraction.read_text(encoding="utf-8")).get("documents", [])
    ids_extraction = [d["doc_id"] for d in documents]
    with catalogue.open(encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        colonnes = lecteur.fieldnames or []
        lignes = list(lecteur)
    if colonnes != COLONNES_CATALOGUE:
        rapport.erreur("colonnes", "", f"colonnes {colonnes} au lieu de {COLONNES_CATALOGUE}")
    ids_catalogue = [ligne.get("doc_id", "") for ligne in lignes]
    for doc_id in _doublons(ids_extraction):
        rapport.erreur("extraction_en_double", doc_id, "plusieurs extractions pour ce doc_id")
    for doc_id in _doublons(ids_catalogue):
        rapport.erreur("catalogue_en_double", doc_id, "plusieurs lignes de catalogue pour ce doc_id (attendu : une)")
    for doc_id in sorted(set(ids_extraction) | set(ids_catalogue)):
        if not motif.match(doc_id):
            rapport.erreur("doc_id_invalide", doc_id, f"ne suit pas {regex}")
        if reference is not None and doc_id not in reference:
            rapport.erreur("hors_manifeste", doc_id, "absent du manifeste")
    for doc_id in sorted(set(ids_extraction) - set(ids_catalogue)):
        rapport.erreur("sans_ligne_catalogue", doc_id, "extrait mais absent du catalogue")
    for doc_id in sorted(set(ids_catalogue) - set(ids_extraction)):
        rapport.erreur("ligne_orpheline", doc_id, "ligne de catalogue sans extraction")
    par_id = {d["doc_id"]: d for d in documents}
    for ligne in lignes:
        doc_id = ligne.get("doc_id", "")
        champs = par_id.get(doc_id, {}).get("champs")
        if champs is None:
            continue
        for nom in ("theme", "auteurs", "encadrants", "annee", "resume"):
            attendu = _texte_champ(champs.get(nom))
            if (ligne.get(nom) or "") != attendu:
                rapport.erreur("valeur_differente", doc_id, f"{nom} : le catalogue ne reprend pas l'extraction")
    if reference is not None:
        for doc_id in sorted(reference - set(ids_extraction)):
            rapport.avert("non_extrait", doc_id, "document du manifeste sans extraction")
    rapport.compteurs = {"extractions": len(ids_extraction), "lignes_catalogue": len(ids_catalogue)}
    return rapport


# --- 3. Inventaire final avec SHA-256 -----------------------------------------------------------------
def controler_inventaire(racine: Path, attendus: list[str], sortie_csv: Path, sortie_sha: Path | None = None) -> Rapport:
    """Écrit l'inventaire (chemin, présent, octets, SHA-256) et signale tout artefact manquant ou vide."""
    rapport = Rapport("inventaire")
    lignes: list[dict[str, object]] = []
    presents: list[Path] = []
    for relatif in attendus:
        fichier = racine / relatif
        if not fichier.is_file():
            rapport.erreur("artefact_manquant", relatif, "fichier absent")
            lignes.append({"chemin": relatif, "present": "non", "octets": "", "sha256": ""})
            continue
        if fichier.stat().st_size == 0:
            rapport.erreur("artefact_vide", relatif, "fichier vide")
        lignes.append({"chemin": relatif, "present": "oui", "octets": fichier.stat().st_size, "sha256": sha256_fichier(fichier)})
        presents.append(fichier)
    sortie_csv.parent.mkdir(parents=True, exist_ok=True)
    with sortie_csv.open("w", encoding="utf-8", newline="") as f:
        ecrivain = csv.DictWriter(f, fieldnames=["chemin", "present", "octets", "sha256"], lineterminator="\n")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    if sortie_sha is not None and presents:
        ecrire_sha256sums(presents, racine, sortie_sha)
    rapport.compteurs = {"attendus": len(attendus), "presents": len(presents)}
    return rapport


# --- Ligne de commande --------------------------------------------------------------------------------
def _lire_attendus(chemin: Path) -> list[str]:
    lignes = (ligne.strip() for ligne in chemin.read_text(encoding="utf-8").splitlines())
    return [ligne for ligne in lignes if ligne and not ligne.startswith("#")]


def main(argv: list[str] | None = None) -> int:
    parseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sous = parseur.add_subparsers(dest="commande", required=True)
    for nom in ("detection", "extraction", "inventaire"):
        p = sous.add_parser(nom)
        p.add_argument("--rapport", type=Path, help="rapport JSON de sortie")
        if nom != "inventaire":
            p.add_argument("--reference", type=Path, help="documents.json ou CSV du manifeste")
            p.add_argument("--regex", default=DOC_ID_RE, help=f"format des doc_id (défaut {DOC_ID_RE})")
    sous.choices["detection"].add_argument("--dataset", type=Path, required=True)
    sous.choices["extraction"].add_argument("--extraction", type=Path, required=True)
    sous.choices["extraction"].add_argument("--catalogue", type=Path, required=True)
    sous.choices["inventaire"].add_argument("--racine", type=Path, required=True)
    sous.choices["inventaire"].add_argument("--attendus", type=Path, required=True, help="un chemin relatif par ligne")
    sous.choices["inventaire"].add_argument("--sortie", type=Path, required=True, help="inventaire CSV")
    sous.choices["inventaire"].add_argument("--sha256sums", type=Path)
    a = parseur.parse_args(argv)
    if a.commande == "inventaire":
        rapport = controler_inventaire(a.racine, _lire_attendus(a.attendus), a.sortie, a.sha256sums)
    else:
        reference = ids_reference(a.reference) if a.reference else None
        if a.commande == "detection":
            rapport = controler_detection(a.dataset, reference, a.regex)
        else:
            rapport = controler_extraction(a.extraction, a.catalogue, reference, a.regex)
    if a.rapport:
        a.rapport.parent.mkdir(parents=True, exist_ok=True)
        a.rapport.write_text(json.dumps(rapport.en_dict(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{rapport.nom} : {len(rapport.erreurs)} erreur(s), {len(rapport.avertissements)} avertissement(s), {rapport.compteurs}")
    for e in rapport.erreurs[:20]:
        print(f"  ERREUR {e['code']} {e['doc_id']} : {e['message']}")
    return 0 if rapport.valide else 1


if __name__ == "__main__":
    sys.exit(main())
