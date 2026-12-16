"""Construction du corpus synthétique v1 : PDF, images de pages, transcriptions, manifeste et annotations.

Usage : ``python -m sous_axe_1_1_corpus.construire_corpus`` depuis ``ai-service/axe1``.
Chaque document dépend uniquement de la graine globale et de son rang, ce qui
rend le corpus identique quel que soit l'ordre d'exécution des processus.
"""

from __future__ import annotations

import argparse
import random
import shutil
from dataclasses import dataclass
from multiprocessing import Pool
from pathlib import Path
from typing import Any

from commun.config import Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES, VERSION_CONTRAT
from commun.fichiers_json import ecrire_json
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from sous_axe_1_1_corpus.contenu import ContenuDocument, generer_contenu
from sous_axe_1_1_corpus.rendu_pdf import construire_pdf_numerique
from sous_axe_1_1_corpus.scan import ParametresDegradation, construire_pdf_scan, rendre_pages, tourner_boite

NOM_CORPUS = "mnemia-synthetique-v1"
journal = configurer_journal("corpus")


@dataclass(frozen=True)
class Tache:
    rang: int
    doc_id: str
    label: str
    est_scan: bool
    graine: int
    source_doublon: str | None = None
    mode_doublon: str | None = None


def identifiant(rang: int) -> str:
    return f"MNM-{rang:06d}"


def _champs_verite(contenu: ContenuDocument) -> dict[str, Any]:
    return {
        "theme": contenu.theme,
        "auteurs": contenu.auteurs,
        "encadrants": contenu.encadrants,
        "annee": str(contenu.annee),
        "resume": contenu.resume,
    }


def _produire(tache: Tache, config: Configuration) -> dict[str, Any]:
    """Produit un document et renvoie ses entrées de manifeste, d'annotation et de transcription."""
    c = config.section("corpus")
    generateur = random.Random(tache.graine)
    contenu = generer_contenu(tache.label, generateur, (c["annees"][0], c["annees"][1]), c["proportion_resume"])
    nb_pages = generateur.randint(c["pages_min"], c["pages_max"])
    numerique = config.chemin("caches") / "numerique" / f"{tache.doc_id}.pdf"
    rendu = construire_pdf_numerique(contenu, numerique, nb_pages, generateur)
    nb_pages = len(rendu.pages)
    final = config.chemin("pdf") / f"{tache.doc_id}.pdf"
    final.parent.mkdir(parents=True, exist_ok=True)
    dpi_rendu, dpi_scan = c["dpi_rendu"], c["dpi_scan"]
    zones_pixels: dict[str, list[float]] = {}
    parametres = None
    if tache.est_scan:
        parametres = ParametresDegradation.tirer(generateur)
        pages_scan = construire_pdf_scan(numerique, final, dpi_scan, parametres, tache.graine)
        largeur, hauteur = pages_scan[0].size
        for classe, boite in rendu.zones.items():
            en_pixels_scan = [v * dpi_scan / 72 for v in boite]
            tournee = tourner_boite(en_pixels_scan, parametres.angle_deg, largeur, hauteur)
            zones_pixels[classe] = [v * dpi_rendu / dpi_scan for v in tournee]
    else:
        shutil.copyfile(numerique, final)
        zones_pixels = {k: [v * dpi_rendu / 72 for v in b] for k, b in rendu.zones.items()}

    pages_entree = []
    dossier_pages = config.chemin("pages")
    dossier_pages.mkdir(parents=True, exist_ok=True)
    for numero, image in enumerate(rendre_pages(final, dpi_rendu), start=1):
        chemin_image = dossier_pages / f"{tache.doc_id}_p{numero}.png"
        image.save(chemin_image, optimize=True)
        pages_entree.append(
            {
                "page": numero,
                "image": chemin_image.relative_to(config.racine_donnees).as_posix(),
                "largeur": image.width,
                "hauteur": image.height,
                "sha256": sha256_fichier(chemin_image),
            }
        )
    transcription = {
        "doc_id": tache.doc_id,
        "source": "verite_generateur",
        "pages": [{"page": i + 1, "texte": "\n".join(p.lignes)} for i, p in enumerate(rendu.pages)],
    }
    ecrire_json(config.chemin("transcriptions") / f"{tache.doc_id}.json", transcription)

    memoire = tache.label == "memoire"
    boites = (
        [
            {"classe": classe, "x0": round(b[0], 2), "y0": round(b[1], 2), "x1": round(b[2], 2), "y1": round(b[3], 2)}
            for classe in CLASSES_ZONES
            if (b := zones_pixels.get(classe))
        ]
        if memoire
        else []
    )
    vide = {"theme": "", "auteurs": [], "encadrants": [], "annee": "", "resume": ""}
    provenance = f"synthétique : générateur mnemia-axe1 v1, graine {tache.graine}, aucune donnée réelle"
    if tache.source_doublon:
        provenance += f" ; doublon injecté ({tache.mode_doublon})"
    return {
        "document": {
            "doc_id": tache.doc_id,
            "fichier": final.relative_to(config.racine_donnees).as_posix(),
            "sha256": sha256_fichier(final),
            "type_pdf": "scan" if tache.est_scan else "numerique",
            "label": tache.label,
            "sous_type": contenu.sous_type,
            "annee": contenu.annee,
            "nb_pages": nb_pages,
            "pages": pages_entree,
            "provenance": provenance,
        },
        "annotation": {
            "doc_id": tache.doc_id,
            "label": tache.label,
            "page": 1,
            "largeur": pages_entree[0]["largeur"],
            "hauteur": pages_entree[0]["hauteur"],
            "boites": boites,
            "champs": _champs_verite(contenu) if memoire else vide,
            "page_resume": rendu.page_resume if memoire else None,
            "texte_annee": rendu.annee_texte if memoire else "",
        },
        "degradation": parametres.__dict__ if parametres else None,
    }


def _produire_avec_config(arguments: tuple[Tache, Path | None]) -> dict[str, Any]:
    tache, fichier = arguments
    return _produire(tache, charger_configuration(fichier))


def planifier(config: Configuration) -> list[Tache]:
    """Tire le label et le type de chaque document, puis ajoute les doublons injectés."""
    c = config.section("corpus")
    graine = config.section("projet")["graine_globale"]
    tirage = random.Random(graine)
    taches = []
    for rang in range(1, c["nombre_documents"] + 1):
        label = "memoire" if tirage.random() < c["proportion_memoire"] else "autre"
        est_scan = tirage.random() < c["proportion_scans"]
        taches.append(Tache(rang, identifiant(rang), label, est_scan, graine * 1000 + rang))
    sources = tirage.sample(taches, c["doublons_injectes"])
    for k, source in enumerate(sources):
        rang = c["nombre_documents"] + k + 1
        # Copie exacte (même graine, même type) ou re-numérisation (type inversé).
        mode = "copie_exacte" if k % 2 == 0 else "autre_rendu"
        est_scan = source.est_scan if mode == "copie_exacte" else not source.est_scan
        taches.append(Tache(rang, identifiant(rang), source.label, est_scan, source.graine, source.doc_id, mode))
    return taches


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--config", type=Path, default=None)
    analyseur.add_argument("--processus", type=int, default=4)
    arguments = analyseur.parse_args()
    config = charger_configuration(arguments.config)
    taches = planifier(config)
    journal.info("production de %d documents sous %s", len(taches), config.racine_donnees)
    with Pool(arguments.processus) as pool:
        resultats = pool.map(_produire_avec_config, [(t, arguments.config) for t in taches], chunksize=4)
    documents = [r["document"] for r in resultats]
    annotations = [{k: v for k, v in r["annotation"].items() if k != "texte_annee"} for r in resultats]
    ecrire_json(
        config.chemin("manifeste"),
        {"version_contrat": VERSION_CONTRAT, "corpus": NOM_CORPUS, "synthetique": True, "documents": documents},
        schema="documents",
    )
    ecrire_json(
        config.chemin("annotations"),
        {
            "version_contrat": VERSION_CONTRAT,
            "classes": CLASSES_ZONES,
            "repere": "pixels de l'image de page rendue au dpi_rendu, origine en haut à gauche",
            "annotations": annotations,
        },
        schema="annotations",
    )
    complements = {
        r["document"]["doc_id"]: {"texte_annee": r["annotation"]["texte_annee"], "degradation": r["degradation"]}
        for r in resultats
    }
    ecrire_json(config.chemin("caches") / "complements_generation.json", complements)
    verite_doublons = [
        {"doc_id": t.doc_id, "source": t.source_doublon, "mode": t.mode_doublon} for t in taches if t.source_doublon
    ]
    ecrire_json(config.chemin("caches") / "doublons_injectes_verite.json", verite_doublons)
    journal.info("corpus écrit : %d documents, %d pages", len(documents), sum(d["nb_pages"] for d in documents))


if __name__ == "__main__":
    main()
