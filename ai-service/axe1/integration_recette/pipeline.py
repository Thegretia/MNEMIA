"""Pipeline intégré de l'axe 1 : ingestion, classification, détection, extraction, catalogue.

Usage : ``python -m integration_recette.pipeline --entree <pdf, image ou dossier> --sortie <dossier>``.
Les images JPG et PNG (couvertures photographiées) sont converties en PDF d'une page.
Les modèles sont ceux de la version active du registre (ou ``--version``). Sans
registre, par exemple depuis un clone neuf, la chaîne charge la version publiée
dans ``modeles_publies/`` (``--source publiee``, ou ``auto`` par défaut).
v1.2.0 est la version principale (D26) : règles des vraies couvertures, résumé, numérotation d'un fichier au nom
quelconque et, si ses poids privés sont dans ``modeles/``, YOLOv8n. v1.0.0, version de la recette, reprend un document
que v1.2.0 n'a pas pu traiter. ``--version`` impose une version, sans secours (docs/pipeline_vrais_memoires.md).
L'ajout d'un document ne modifie aucun poids : les cas à faible confiance
partent dans la file de vérification humaine.
"""

from __future__ import annotations

import argparse
import csv
import os
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber
import torch

from commun.config import Configuration, charger_configuration
from commun.contrats import COLONNES_CATALOGUE, SEPARATEUR_PERSONNES, VERSION_CONTRAT
from commun.corpus import FICHIER_REGISTRE, RegistreIdentifiants, doc_id_depuis_nom
from commun.delai import DelaiDepasse
from commun.fichiers_json import ecrire_json
from commun.hachage import sha256_fichier
from commun.images import est_image, image_en_pdf, lister_entrees
from commun.journalisation import configurer_journal
from commun.orientation import remettre_a_l_endroit
from integration_recette.boucle_controlee.promotion import ajouter_a_la_file
from integration_recette.boucle_controlee.registre import lire, version_active
from integration_recette.version_publiee import RACINE_PUBLIEE, lire_manifeste, versions_disponibles
from sous_axe_1_1_corpus.scan import compter_pages, facteur_a4, rendre_pages
from sous_axe_1_2_classification.donnees import image_couverture, texte_document
from sous_axe_1_2_classification.inference_classification import ParametresDecision, decider, texte_exploitable, traiter_lot
from sous_axe_1_2_classification.modeles import Modele
from sous_axe_1_2_classification.persistance import charger
from sous_axe_1_3_detection.detecteurs import DetecteurYOLO, HeuristiqueMiseEnPage, ZonesFixes, meilleure_par_classe
from sous_axe_1_3_detection.donnees_detection import Couverture
from sous_axe_1_3_detection.regles_couverture_reelle import (
    DetecteurCombine,
    DetecteurCouvertures,
    HeuristiqueCouvertures,
    HeuristiqueLibelles,
)
from sous_axe_1_4_extraction.export_catalogue import Rapport, verifier_catalogue
from sous_axe_1_4_extraction.extraire import ParametresExtraction, extraire_document, temps_cpu
from sous_axe_1_4_extraction.ocr import MoteurOCR, creer_moteur

CARACTERES_MIN_TEXTE_NATIF = 20
LONGUEUR_MIN_TEXTE = 20
MARGE_INCERTITUDE = 0.1
# Couverture et page suivante (résumé) : la chaîne ne lit rien au-delà.
PAGES_LUES = 2
CHAMPS_COUVERTURE = ("theme", "auteurs", "encadrants", "annee")
journal = configurer_journal("pipeline")


@dataclass
class ModelesCharges:
    version: str
    image: Modele
    texte: Modele
    poids_image: float
    seuil: float
    seuil_image_seule: float
    detecteur: Any
    moteur: MoteurOCR
    extraction: ParametresExtraction
    seuil_texte_seul: float | None = None
    orientation: dict[str, Any] | None = None
    # La version numérote elle-même un fichier déposé sous un nom quelconque, avec le registre privé (v1.2.0, D25).
    numerotation_automatique: bool = False

    def decision(self) -> ParametresDecision:
        return ParametresDecision(self.poids_image, self.seuil, self.seuil_image_seule, self.seuil_texte_seul)


SOURCES = ("auto", "registre", "publiee")


def version_publiee_par_defaut(config: Configuration) -> str:
    """Version de la configuration (``projet.version``) si elle est publiée, sinon la dernière publiée."""
    attendue = "v" + str(config.section("projet")["version"]).removeprefix("v")
    disponibles = versions_disponibles()
    if attendue in disponibles or not disponibles:
        return attendue
    return disponibles[-1]


def version_de_secours(config: Configuration, principale: str) -> str | None:
    """Version de secours de la configuration (``projet.version_secours``) ; None si absente ou égale à la principale."""
    secours = config.section("projet").get("version_secours")
    nom = "v" + str(secours).removeprefix("v") if secours else None
    return nom if nom != principale and nom in versions_disponibles() else None


def entree_de_version(config: Configuration, version: str | None, source: str) -> tuple[dict[str, Any], Path]:
    """Entrée de version (format du registre) et racine de ses fichiers de poids.

    ``registre`` : version active ou ``version`` du registre privé. ``publiee`` : manifeste de
    ``modeles_publies/``. ``auto`` : le registre s'il désigne une version, sinon la version publiée.
    """
    if source not in SOURCES:
        raise ValueError(f"source inconnue : {source}")
    chemin_registre = config.chemin_boucle("registre")
    registre = lire(chemin_registre)
    if source == "registre" or (source == "auto" and (registre["actif"] if version is None else version in registre["versions"])):
        entree = version_active(chemin_registre) if version is None else {"version": version, **registre["versions"][version]}
        return entree, config.chemin("modeles")
    choisie = version or version_publiee_par_defaut(config)
    journal.info("modèles chargés depuis la version publiée %s", choisie)
    return lire_manifeste(choisie), RACINE_PUBLIEE


def charger_yolo_prive(bloc: dict[str, Any] | None, racine_privee: Path) -> DetecteurYOLO | None:
    """YOLOv8n entraîné sur de vraies pages : poids dans le dossier privé des modèles, jamais dans le dépôt.

    Poids ou Ultralytics absents : la version fonctionne sans YOLO et le journal le dit. Poids présents mais
    d'empreinte différente : erreur, car la version ne serait plus celle du manifeste."""
    if not bloc:
        return None
    poids = racine_privee / bloc["poids"]
    if not poids.is_file():
        journal.warning("poids YOLOv8n privés absents (%s) : détection par règles seules", bloc["poids"])
        return None
    if sha256_fichier(poids) != bloc["sha256"]:
        raise RuntimeError("poids YOLOv8n privés : empreinte différente du manifeste")
    try:
        return DetecteurYOLO(poids, bloc["taille_image"])
    except ImportError:
        journal.warning("Ultralytics absent : détection par règles seules")
        return None


def charger_version(config: Configuration, version: str | None = None, source: str = "auto") -> ModelesCharges:
    entree, racine_modeles = entree_de_version(config, version, source)
    composants = entree["composants"]
    parametres = config.section("classification")
    c = composants["classification"]
    image = charger(c["image"]["nom"], parametres, racine_modeles / c["image"]["dossier"], c["image"]["empreintes"])
    texte = charger(c["texte"]["nom"], parametres, racine_modeles / c["texte"]["dossier"], c["texte"]["empreintes"])
    d = composants["detection"]
    detecteur: Any
    if d["methode"] == "yolov8n":
        poids = racine_modeles / d["poids"]
        if sha256_fichier(poids) != d["sha256"]:
            raise RuntimeError("poids YOLOv8n : empreinte différente du registre")
        detecteur = DetecteurYOLO(poids, config.section("detection")["taille_image_yolo"])
    elif d["methode"] in ("combinee", "couvertures"):
        yolo = charger_yolo_prive(d.get("yolo"), config.chemin("modeles"))
        confiance = d["yolo"]["confiance_min"] if d.get("yolo") else 0.25
        dpi = config.section("corpus")["dpi_rendu"]
        if d["methode"] == "couvertures":
            detecteur = DetecteurCouvertures(HeuristiqueCouvertures(dpi), yolo, confiance)
        else:
            detecteur = DetecteurCombine(HeuristiqueLibelles(dpi), yolo, confiance)
    elif d["methode"] == "zones_fixes":
        detecteur = ZonesFixes()
        detecteur.medianes = {k: np.array(v) for k, v in d["medianes"].items()}
    else:
        detecteur = HeuristiqueMiseEnPage(config.section("corpus")["dpi_rendu"])
    e = composants["extraction"]
    ex = config.section("extraction")
    moteur = creer_moteur(e["moteur"], ex["langue_tesseract"], ex["psm_tesseract"], tuple(ex["langues_easyocr"]))
    parametres_extraction = ParametresExtraction(
        config.section("corpus")["dpi_rendu"],
        ex["dpi_ocr"],
        e["marge"],
        e["pretraitement"],
        e.get("pages_max_resume", ex["pages_max_resume"]),
        e.get("regles", "figees"),
        e.get("resume_etendu", False),
    )
    return ModelesCharges(
        entree["version"],
        image,
        texte,
        c["poids_image"],
        c["seuil"],
        c["seuil_image_seule"],
        detecteur,
        moteur,
        parametres_extraction,
        c.get("seuil_texte_seul"),
        # Remise à l'endroit : propre à la version quand elle la déclare, sinon celle de la configuration.
        e.get("orientation", ex.get("orientation", {"active": False})),
        bool(composants.get("entree", {}).get("numerotation_automatique", False)),
    )


def detecter_type(chemin_pdf: Path) -> str:
    """Numérique si la première page porte une couche texte exploitable, sinon scan."""
    with pdfplumber.open(chemin_pdf) as pdf:
        return "numerique" if len(pdf.pages[0].chars) >= CARACTERES_MIN_TEXTE_NATIF else "scan"


def traiter_document(
    doc_id: str, chemin_pdf: Path, modeles: ModelesCharges, config: Configuration, travail: Path, file: Path | None
) -> dict[str, Any]:
    """Traite un PDF ; ``file`` vaut None quand aucun cas ne doit partir en vérification (test scellé).

    Les motifs de vérification sont toujours rendus dans ``motifs`` ; ``file`` ne décide que de leur écriture sur disque."""
    debut = temps_cpu()
    etapes: dict[str, float] = {}
    dpi = config.section("corpus")["dpi_rendu"]
    type_pdf = detecter_type(chemin_pdf)
    extraction_p = modeles.extraction
    if extraction_p.regles == "couvertures" and type_pdf == "scan":
        # Photo déposée avec une page bien plus grande que l'A4 : ramenée à l'A4, sinon l'OCR est lent et illisible (D23).
        facteur = facteur_a4(chemin_pdf)
        dpi = max(1, round(dpi * facteur))
        extraction_p = replace(extraction_p, dpi_rendu=dpi, dpi_ocr=max(1, round(extraction_p.dpi_ocr * facteur)))
    pages = rendre_pages(chemin_pdf, dpi, PAGES_LUES)
    rotations = [0] * len(pages)
    orientation = modeles.orientation or {}
    if type_pdf == "scan" and orientation.get("active", False):
        # Pages photographiées ou tournées : remises à l'endroit avant classification, détection et OCR (règle 10).
        corrigees = [
            remettre_a_l_endroit(page, float(orientation["confiance_min"]), bool(orientation.get("verifier", False))) for page in pages
        ]
        pages, rotations = [p for p, _ in corrigees], [r for _, r in corrigees]
    nb_pages = compter_pages(chemin_pdf)
    chemins_pages = []
    for numero, image in enumerate(pages, start=1):
        chemin = travail / f"{doc_id}_p{numero}.png"
        image.save(chemin)
        chemins_pages.append(chemin)
    document = {
        "doc_id": doc_id,
        "fichier": str(chemin_pdf.resolve()),
        "type_pdf": type_pdf,
        "nb_pages": nb_pages,
        "pages": [{"page": i + 1, "image": str(c)} for i, c in enumerate(chemins_pages)],
    }
    if any(rotations):
        journal.info("%s : pages remises à l'endroit, rotations %s", doc_id, rotations)
    etapes["ingestion"] = temps_cpu() - debut
    repere = temps_cpu()
    variante = modeles.extraction.variante_pretraitement
    # Chaque modalité est lue à part : l'échec de l'une laisse l'autre décider (wrapper commun, J2 DJONTU).
    try:
        texte = texte_document(document, Path("/"), variante)
    except DelaiDepasse:
        raise
    except Exception as erreur:  # lecture du texte en échec : la décision passe à l'image seule
        journal.warning("%s : texte illisible (%s), image seule", doc_id, erreur)
        texte = ""
    vignette = None
    score_image: float | None = None
    if chemins_pages:
        vignette = image_couverture(chemins_pages[0])[None, ...]
        if hasattr(modeles.image, "predire_chemins"):  # branche en transfert : lit la page en couleur
            brut = float(modeles.image.predire_chemins([chemins_pages[0]])[0])
            score_image = None if np.isnan(brut) else brut
        else:
            score_image = float(modeles.image.predire(vignette, [texte])[0])
    score_texte: float | None = None
    if texte_exploitable(texte, LONGUEUR_MIN_TEXTE):
        score_texte = float(modeles.texte.predire(vignette if vignette is not None else np.zeros((1, 1, 1)), [texte])[0])
    classification = decider(score_image, score_texte, modeles.decision())
    label, fusion, seuil = classification["label_predit"], classification["score_fusion"], classification["seuil"]
    prediction: dict[str, Any] = {"doc_id": doc_id, "classification": classification}
    motifs: list[dict[str, Any]] = []
    if classification["modalites"] == ["image"]:
        # Branche image seule peu fiable sur le corpus actuel (docs/1_2_classification/fusion_calibree.md).
        motifs.append(_motif("classification", "image_seule", "texte illisible : décision sur l'image seule", label, fusion))
    elif abs(fusion - seuil) < MARGE_INCERTITUDE:
        motifs.append(_motif("classification", "proche_du_seuil", "classification proche du seuil", label, fusion))
    etapes["classification"] = temps_cpu() - repere
    extraction = None
    if label == "memoire":
        repere = temps_cpu()
        couverture = Couverture(doc_id, chemins_pages[0], pages[0].width, pages[0].height, type_pdf, chemin_pdf, -1, [])
        boites = meilleure_par_classe(modeles.detecteur.predire(couverture), config.section("detection")["seuil_confiance"])
        boites = borner_zones(boites, pages[0].width, pages[0].height)
        prediction["detection"] = {"page": 1, "methode": modeles.detecteur.nom, "boites": boites}
        etapes["detection"] = temps_cpu() - repere
        repere = temps_cpu()
        extraction = extraire_document(document, Path("/"), boites, modeles.moteur, extraction_p, rotations)
        seuil_confiance = config.section("boucle")["seuil_confiance_verification"]
        for champ, contenu in extraction["champs"].items():
            valeur, confiance = contenu["valeur"], contenu["confiance"]
            if confiance is not None and confiance < seuil_confiance:
                motifs.append(_motif(champ, "confiance_faible", f"confiance faible sur {champ}", valeur, confiance))
            elif champ in CHAMPS_COUVERTURE and not valeur:
                motifs.append(_motif(champ, "non_trouve", f"{champ} non trouvé", valeur, confiance))
        etapes["extraction"] = temps_cpu() - repere
    if file is not None:
        for m in motifs:
            ajouter_a_la_file(file, doc_id, 1, m["message"], m["valeur"], m["confiance"])
    duree = temps_cpu() - debut
    return {
        "prediction": prediction,
        "extraction": extraction,
        "temps_cpu_s": duree,
        "etapes_cpu_s": etapes,
        "nb_pages": nb_pages,
        "type_pdf": type_pdf,
        "motifs": motifs,
        # Page sur laquelle les zones sont exprimées, une fois remise à l'endroit.
        "couverture": {"largeur": pages[0].width, "hauteur": pages[0].height, "rotation": rotations[0]} if pages else None,
    }


def _motif(champ: str, code: str, message: str, valeur: Any, confiance: float | None) -> dict[str, Any]:
    return {"champ": champ, "code": code, "message": message, "valeur": valeur, "confiance": confiance}


def borner_zones(boites: list[dict[str, Any]], largeur: int, hauteur: int) -> list[dict[str, Any]]:
    """Ramène les zones dans la page : le contrat refuse une coordonnée négative et ferait perdre tout le lot (D25)."""
    bornees = []
    for b in boites:
        zone = {
            **b,
            "x0": max(0.0, b["x0"]),
            "y0": max(0.0, b["y0"]),
            "x1": min(float(largeur), b["x1"]),
            "y1": min(float(hauteur), b["y1"]),
        }
        if zone["x1"] > zone["x0"] and zone["y1"] > zone["y0"]:
            bornees.append(b if all(zone[c] == b[c] for c in ("x0", "y0", "x1", "y1")) else zone)
    return bornees


def nom_affichable(chemin: Path) -> str:
    """Nom du fichier déposé, tel quel ; un octet non UTF-8 est remplacé pour ne pas bloquer l'écriture du catalogue."""
    return os.fsencode(chemin.name).decode("utf-8", errors="replace")


def ligne_catalogue(extraction: dict[str, Any], type_pdf: str, filename: str) -> dict[str, str]:
    champs = extraction["champs"]
    return {
        "doc_id": extraction["doc_id"],
        "filename": filename,
        "theme": champs["theme"]["valeur"],
        "auteurs": SEPARATEUR_PERSONNES.join(champs["auteurs"]["valeur"]),
        "encadrants": SEPARATEUR_PERSONNES.join(champs["encadrants"]["valeur"]),
        "annee": champs["annee"]["valeur"],
        "resume": champs["resume"]["valeur"],
        "type_pdf": type_pdf,
        "source_extraction": extraction["source"],
    }


def controler_catalogue(chemin: Path, attendus: int) -> list[str]:
    """Relit catalogue.csv avec le contrôle de BEBEY (contrat, colonnes, doublons, effectif) ; renvoie les erreurs."""
    rapport = Rapport()
    verifier_catalogue(chemin, {"colonnes": COLONNES_CATALOGUE, "separateur": ","}, attendus, rapport)
    return list(rapport.erreurs)


def executer(
    chemins: list[Path],
    sortie: Path,
    config: Configuration,
    version: str | None = None,
    alimenter_file: bool = True,
    registre: RegistreIdentifiants | None = None,
    source: str = "auto",
) -> dict[str, Any]:
    """Traite les PDF et écrit les trois sorties du contrat ; le test scellé n'alimente jamais la file.

    Identifiant : lu dans le nom du fichier (MNM-XXXXXX) ; un PDF sans identifiant reçoit celui du registre
    privé des documents réels, donné par ``registre`` ou ouvert par la version elle-même (v1.2.0). Sinon (v1.0.0,
    v1.1.0) il est rejeté dans erreurs.json.

    Secours : quand aucune ``version`` n'est demandée, un document en échec est repris par ``projet.version_secours``,
    inscrit dans ``predictions.json`` (``modeles.secours``) et envoyé en vérification. Une version demandée travaille
    seule : l'évaluation scellée et les comparaisons ne mélangent jamais deux versions."""
    torch.set_num_threads(1)
    file = config.chemin_boucle("file_verification") if alimenter_file else None
    modeles = charger_version(config, version, source)
    nom_secours = version_de_secours(config, modeles.version) if version is None else None
    repris: list[str] = []
    enregistrer = registre is not None
    if registre is None and modeles.numerotation_automatique:
        # Numéros réservés d'avance sous verrou : deux envois simultanés ne reçoivent pas le même identifiant.
        sans_id = [sha256_fichier(c) for c in chemins if doc_id_depuis_nom(c.name) is None]
        registre = RegistreIdentifiants.reserver(config.racine_donnees / FICHIER_REGISTRE, sans_id)
        enregistrer = False
    sortie.mkdir(parents=True, exist_ok=True)
    secours: dict[str, ModelesCharges] = {}
    with tempfile.TemporaryDirectory() as dossier:

        def traiter(doc_id: str, chemin: Path) -> dict[str, Any]:
            pdf = image_en_pdf(chemin, Path(dossier) / f"{doc_id}.pdf") if est_image(chemin) else chemin
            try:
                resultat = traiter_document(doc_id, pdf, modeles, config, Path(dossier), file)
            except Exception as erreur:
                if nom_secours is None:
                    raise
                journal.warning("%s en échec avec %s (%s) : repris par %s", doc_id, modeles.version, type(erreur).__name__, nom_secours)
                if nom_secours not in secours:
                    secours[nom_secours] = charger_version(config, nom_secours, "publiee")
                resultat = traiter_document(doc_id, pdf, secours[nom_secours], config, Path(dossier), file)
                repris.append(doc_id)
                if file is not None:
                    ajouter_a_la_file(file, doc_id, 1, f"traité par la version de secours {nom_secours}", type(erreur).__name__, None)
            journal.info("%s traité en %.2f s CPU", doc_id, resultat["temps_cpu_s"])
            return {**resultat, "filename": nom_affichable(chemin)}

        resultats, erreurs = traiter_lot(chemins, traiter, journal.error, registre)
    if registre is not None and enregistrer:
        registre.enregistrer()
    ecrire_json(sortie / "erreurs.json", {"documents_en_erreur": len(erreurs), "erreurs": erreurs})
    predictions = {
        "version_contrat": VERSION_CONTRAT,
        "modeles": {"version": modeles.version, **({"secours": {"version": nom_secours, "doc_id": repris}} if repris else {})},
        "documents": [r["prediction"] for r in resultats],
    }
    extractions = {
        "version_contrat": VERSION_CONTRAT,
        "configuration": {"version": modeles.version},
        "documents": [r["extraction"] for r in resultats if r["extraction"]],
    }
    ecrire_json(sortie / "predictions.json", predictions, schema="predictions")
    ecrire_json(sortie / "extraction.json", extractions, schema="extraction")
    with (sortie / "catalogue.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=COLONNES_CATALOGUE)
        ecrivain.writeheader()
        for r in resultats:
            if r["extraction"]:
                ecrivain.writerow(ligne_catalogue(r["extraction"], r["type_pdf"], r["filename"]))
    ecarts = controler_catalogue(sortie / "catalogue.csv", len(extractions["documents"]))
    if ecarts:
        raise RuntimeError(f"catalogue.csv non conforme au contrat : {ecarts[0]}")
    temps = [
        {
            "doc_id": r["prediction"]["doc_id"],
            "type_pdf": r["type_pdf"],
            "nb_pages": r["nb_pages"],
            "temps_cpu_s": r["temps_cpu_s"],
            "etapes_cpu_s": r["etapes_cpu_s"],
            "label_predit": r["prediction"]["classification"]["label_predit"],
        }
        for r in resultats
    ]
    ecrire_json(sortie / "temps.json", temps)
    return {"documents": len(resultats), "erreurs": len(erreurs), "temps": temps}


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--entree", type=Path, required=True)
    analyseur.add_argument("--sortie", type=Path, required=True)
    analyseur.add_argument("--version", default=None)
    analyseur.add_argument(
        "--registre",
        type=Path,
        default=None,
        help="registre privé des documents réels : numérote les PDF dont le nom n'est pas MNM-XXXXXX ; automatique avec v1.2.0",
    )
    analyseur.add_argument(
        "--source",
        choices=SOURCES,
        default="auto",
        help="origine des modèles : registre privé, version publiée dans modeles_publies/, ou auto (registre s'il existe)",
    )
    arguments = analyseur.parse_args()
    chemins = lister_entrees(arguments.entree)
    registre = RegistreIdentifiants(arguments.registre) if arguments.registre else None
    bilan = executer(chemins, arguments.sortie, charger_configuration(), arguments.version, registre=registre, source=arguments.source)
    journal.info("%d documents traités, %d en erreur, sorties dans %s", bilan["documents"], bilan["erreurs"], arguments.sortie)


if __name__ == "__main__":
    main()
