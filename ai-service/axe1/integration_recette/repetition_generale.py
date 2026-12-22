"""Répétition générale de l'ouverture du test scellé, sur des documents de développement.

L'ouverture réelle n'a lieu qu'une fois : une panne la consomme. Cette commande rejoue toute la procédure avec une
fausse archive, faite de documents de développement, dans un dossier temporaire : scellement, chiffrement,
déchiffrement, inscription et promotion de la version, garde-fous, exécution de la chaîne, métriques, catalogue, puis
refus d'une seconde ouverture. Un PDF illisible est ajouté pour vérifier qu'il n'arrête pas l'évaluation.

Elle ne lit ni la vraie archive, ni son empreinte, et n'écrit rien dans le dossier privé. Aucun score
n'est publié : ils porteraient sur des documents déjà vus pendant le développement.

Usage, depuis ``ai-service/axe1``, avec ``MNEMIA_AXE1_DONNEES`` qui contient le corpus de développement :
    python -m integration_recette.repetition_generale [--memoires 6 --autres 6] [--sortie bilan.json]
"""

from __future__ import annotations

import argparse
import io
import json
import os
import secrets
import tarfile
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from integration_recette.boucle_controlee.gerer_registre import inscrire_publiee, promouvoir_initiale
from integration_recette.evaluer_test_scelle import FUSEAU, NOM_CATALOGUE, ouvrir
from sous_axe_1_1_corpus.chiffrer_scelle import chiffrer, dechiffrer
from sous_axe_1_1_corpus.decoupage import sceller

SORTIE = RACINE_AXE1 / "resultats" / "recette" / "repetition_generale.json"
NOM_REPETITION = "RÉPÉTITION, aucune autorisation réelle"
DOC_ILLISIBLE, PDF_TRONQUE = "MNM-349999", b"%PDF-1.4 tronque"
journal = configurer_journal("repetition")


def choisir(documents: list[dict[str, Any]], memoires: int, autres: int) -> list[dict[str, Any]]:
    """Mémoires et autres documents, en alternant PDF numériques et scans."""
    choisis = []
    for label, effectif in (("memoire", memoires), ("autre", autres)):
        par_type = [[d for d in documents if d["label"] == label and d["type_pdf"] == t] for t in ("numerique", "scan")]
        melange = [d for paire in zip(*par_type, strict=False) for d in paire]
        choisis += melange[:effectif]
    return choisis


def repeter(version: str, memoires: int, autres: int) -> dict[str, Any]:
    source = charger_configuration()
    documents = lire_json(source.chemin("manifeste"))["documents"]
    annotations = lire_json(source.chemin("annotations"))["annotations"]
    ancienne_racine = os.environ.get("MNEMIA_AXE1_DONNEES")
    with tempfile.TemporaryDirectory() as dossier:
        racine = Path(dossier) / "donnees"
        racine.mkdir()
        for element in source.racine_donnees.iterdir():
            if element.name not in {"scelle", "boucle", "modeles"}:
                (racine / element.name).symlink_to(element, target_is_directory=element.is_dir())
        os.environ["MNEMIA_AXE1_DONNEES"] = str(racine)
        try:
            return _derouler(version, choisir(documents, memoires, autres), annotations, Path(dossier))
        finally:
            if ancienne_racine is None:
                del os.environ["MNEMIA_AXE1_DONNEES"]
            else:
                os.environ["MNEMIA_AXE1_DONNEES"] = ancienne_racine


def _derouler(version: str, documents: list[dict[str, Any]], annotations: list[dict[str, Any]], dossier: Path) -> dict[str, Any]:
    config = charger_configuration()
    ids = {d["doc_id"] for d in documents}
    # Un document dont le PDF est illisible : la chaîne doit le consigner et continuer.
    illisible = {**documents[-1], "doc_id": DOC_ILLISIBLE, "label": "autre", "pages": []}
    archive = sceller(config, documents, [a for a in annotations if a["doc_id"] in ids])
    empreinte = dossier / "repetition.sha256"
    archive = _ajouter_illisible(archive, illisible, config.brute["chemins"]["pdf"])
    empreinte.write_text(f"{sha256_fichier(archive)}  {archive.name}\n", encoding="utf-8")
    attendue = empreinte.read_text(encoding="utf-8").split()[0]

    mot_de_passe = secrets.token_urlsafe(24)
    chiffre = dossier / f"{archive.name}.chiffre"
    chiffrer(archive, chiffre, mot_de_passe, attendue)
    archive.unlink()
    dechiffrer(chiffre, archive, mot_de_passe, attendue)
    journal.info("chiffrement et déchiffrement : archive restituée à l'identique")

    registre = config.chemin_boucle("registre")
    inscrire_publiee(registre, version, config.chemin("modeles"))
    promouvoir_initiale(registre, version, NOM_REPETITION)
    resultats = ouvrir(config, NOM_REPETITION, version, datetime.now(FUSEAU), empreinte, dossier / "resultats")
    lignes = (dossier / "resultats" / NOM_CATALOGUE).read_text(encoding="utf-8").splitlines()
    try:
        ouvrir(config, NOM_REPETITION, version, datetime.now(FUSEAU), empreinte, dossier / "resultats")
        refus = False
    except PermissionError:
        refus = True
    conserves = sorted(p.name for p in (config.chemin("scelle") / f"evaluation_{version}").iterdir())
    controles = {
        "document illisible consigné sans arrêt": resultats["n_non_traites"] == 1,
        "catalogue non vide": len(lignes) > 1,
        "sorties conservées": {"predictions.json", "extraction.json", "catalogue.csv", "erreurs.json"} <= set(conserves),
        "seconde ouverture refusée": refus,
    }
    return {
        "nature": "répétition sur des documents de développement : vérifie la procédure, ne mesure pas la version",
        "version": version,
        "date": resultats["date"],
        "verdict": "REUSSIE" if all(controles.values()) else "ECHEC",
        "controles": controles,
        "documents": resultats["n_documents"],
        "fiches_catalogue": len(lignes) - 1,
        "metriques_calculees": sorted(k for k in resultats if k.startswith("O")),
    }


def _ajouter_illisible(archive: Path, document: dict[str, Any], dossier_pdf: str) -> Path:
    """Réécrit l'archive de répétition avec un PDF tronqué et sa ligne de manifeste."""
    temporaire = archive.with_suffix(".tmp")
    with tarfile.open(archive) as lue, tarfile.open(temporaire, "w", format=tarfile.PAX_FORMAT) as ecrite:
        for membre in lue.getmembers():
            flux = lue.extractfile(membre)
            contenu = flux.read() if flux else b""
            if membre.name == "manifest/documents.json":
                manifeste = json.loads(contenu)
                manifeste["documents"].append(document)
                contenu = json.dumps(manifeste, ensure_ascii=False).encode()
            membre.size = len(contenu)
            ecrite.addfile(membre, io.BytesIO(contenu))
        info = tarfile.TarInfo(f"{dossier_pdf}/{document['doc_id']}.pdf")
        info.size = len(PDF_TRONQUE)
        ecrite.addfile(info, io.BytesIO(PDF_TRONQUE))
    temporaire.replace(archive)
    return archive


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--version", default="v1.0.0")
    analyseur.add_argument("--memoires", type=int, default=6)
    analyseur.add_argument("--autres", type=int, default=6)
    analyseur.add_argument("--sortie", type=Path, default=SORTIE)
    a = analyseur.parse_args(argv)
    bilan = repeter(a.version, a.memoires, a.autres)
    ecrire_json(a.sortie, bilan)
    for nom, reussi in bilan["controles"].items():
        print("ok   " if reussi else "ECHEC", nom)
    print(f"{bilan['documents']} documents, {bilan['fiches_catalogue']} fiches au catalogue, répétition {bilan['verdict']}")
    return 0 if bilan["verdict"] == "REUSSIE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
