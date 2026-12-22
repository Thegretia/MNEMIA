"""Évaluation unique du test scellé, réservée au jour de recette.

Garde-fous : date du jour (fuseau Africa/Douala) au moins égale à la date
d'ouverture configurée, nom du responsable technique qui autorise, version
figée du registre, empreinte SHA-256 de l'archive identique à celle publiée
dans le dépôt, et absence d'ouverture antérieure. L'ouverture est journalisée
avant toute lecture du contenu.
"""

from __future__ import annotations

import argparse
import tarfile
import tempfile
from datetime import date, datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import numpy as np

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from commun.metriques import champ_exact, metriques_binaires
from commun.statistiques import bootstrap_ic
from integration_recette.boucle_controlee.registre import lire as lire_registre
from integration_recette.pipeline import executer
from sous_axe_1_1_corpus.decoupage import FICHIER_EMPREINTE_PUBLIEE, NOM_ARCHIVE
from sous_axe_1_3_detection.donnees_detection import Couverture
from sous_axe_1_3_detection.experiences_detection import map_50

FUSEAU = ZoneInfo("Africa/Douala")
DOSSIER = RACINE_AXE1 / "resultats" / "recette"
CHAMPS = ["theme", "auteurs", "encadrants", "annee", "resume"]
journal = configurer_journal("test_scelle")


def verifier_garde_fous(config: Configuration, autorise_par: str, aujourd_hui: date, version: str) -> Path:
    ouverture = date.fromisoformat(config.section("decoupage")["date_ouverture_test"])
    if aujourd_hui < ouverture:
        raise PermissionError(f"ouverture du test interdite avant le {ouverture.isoformat()}")
    if not autorise_par.strip():
        raise PermissionError("l'ouverture exige le nom du responsable technique")
    if lire_registre(config.chemin_boucle("registre"))["actif"] != version:
        raise PermissionError(f"{version} n'est pas la version active du registre : la figer et la faire promouvoir d'abord")
    journal_ouverture = config.chemin("scelle") / "journal_ouverture.json"
    if journal_ouverture.exists():
        raise PermissionError("le test scellé a déjà été ouvert : une seule évaluation est permise")
    archive = config.chemin("scelle") / NOM_ARCHIVE
    publiee = FICHIER_EMPREINTE_PUBLIEE.read_text(encoding="utf-8").split()[0]
    if sha256_fichier(archive) != publiee:
        raise RuntimeError("empreinte de l'archive différente de celle publiée : évaluation refusée")
    return archive


def evaluer(sortie: Path, extrait: Path) -> dict[str, Any]:
    documents = {d["doc_id"]: d for d in lire_json(extrait / "manifest" / "documents.json")["documents"]}
    annotations = {a["doc_id"]: a for a in lire_json(extrait / "manifest" / "annotations.json")["annotations"]}
    predictions = {p["doc_id"]: p for p in lire_json(sortie / "predictions.json")["documents"]}
    extractions = {e["doc_id"]: e for e in lire_json(sortie / "extraction.json")["documents"]}
    temps = lire_json(sortie / "temps.json")
    ids = sorted(documents)
    y = np.array([int(documents[i]["label"] == "memoire") for i in ids])
    p = np.array([int(predictions[i]["classification"]["label_predit"] == "memoire") for i in ids])
    o1 = metriques_binaires(y, p).__dict__
    positifs = np.where(y == 1)[0]
    o1["ic95_rappel_bootstrap"] = bootstrap_ic(lambda idx: float(p[positifs][idx].mean()), len(positifs))
    memoires = [i for i in ids if documents[i]["label"] == "memoire"]
    couvertures = [
        Couverture(
            i, Path(), annotations[i]["largeur"], annotations[i]["hauteur"], documents[i]["type_pdf"], Path(), -1, annotations[i]["boites"]
        )
        for i in memoires
    ]
    boites = {i: predictions[i].get("detection", {}).get("boites", []) for i in memoires}
    o2, o2_classes = map_50(couvertures, boites)
    corrects: list[bool] = []
    for i in memoires:
        if i in extractions:
            corrects.extend(champ_exact(annotations[i]["champs"][c], extractions[i]["champs"][c]["valeur"]) for c in CHAMPS)
        else:
            # Mémoire non reconnu : ses cinq champs comptent comme faux.
            corrects.extend([False] * len(CHAMPS))
    par_page = [t["temps_cpu_s"] / t["nb_pages"] for t in temps]
    return {
        "n_documents": len(ids),
        "n_memoires": len(memoires),
        "O1_classification": o1,
        "O2_detection": {"map50": o2, "ap50_par_classe": o2_classes, "remarque": "une boîte par classe en sortie du pipeline"},
        "O3_extraction": {"exactitude": float(np.mean(corrects)), "n_champs": len(corrects)},
        "O5_temps": {
            "moyenne_s_par_page": float(np.mean(par_page)),
            "max_s_par_page": float(np.max(par_page)),
            "n_documents": len(par_page),
        },
    }


def conserver_sorties(config: Configuration, sortie: Path, extrait: Path, version: str) -> Path:
    """Garde, dans le dossier privé du scellé, les prédictions du test et sa vérité, pour les analyses qui
    suivent l'unique ouverture (recette O1 de la fusion figée) sans rouvrir l'archive."""
    dossier = config.chemin("scelle") / f"evaluation_{version}"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in ("predictions.json", "extraction.json", "temps.json"):
        if (sortie / nom).is_file():
            (dossier / nom).write_bytes((sortie / nom).read_bytes())
    for nom in ("documents.json", "annotations.json"):
        if (extrait / "manifest" / nom).is_file():
            (dossier / nom).write_bytes((extrait / "manifest" / nom).read_bytes())
    return dossier


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--autorise-par", required=True, help="nom du responsable technique")
    analyseur.add_argument("--version", required=True, help="version figée du registre")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    maintenant = datetime.now(FUSEAU)
    archive = verifier_garde_fous(config, arguments.autorise_par, maintenant.date(), arguments.version)
    ecrire_json(
        config.chemin("scelle") / "journal_ouverture.json",
        {
            "date": maintenant.isoformat(timespec="seconds"),
            "autorise_par": arguments.autorise_par,
            "version": arguments.version,
            "sha256": sha256_fichier(archive),
        },
    )
    with tempfile.TemporaryDirectory() as dossier:
        extrait = Path(dossier) / "test"
        with tarfile.open(archive) as tar:
            tar.extractall(extrait, filter="data")
        sortie = Path(dossier) / "sorties"
        pdfs = sorted((extrait / config.brute["chemins"]["pdf"]).glob("*.pdf"))
        executer(pdfs, sortie, config, arguments.version, alimenter_file=False)
        resultats = evaluer(sortie, extrait)
        conserver_sorties(config, sortie, extrait, arguments.version)
    resultats["version"] = arguments.version
    resultats["autorise_par"] = arguments.autorise_par
    resultats["date"] = maintenant.isoformat(timespec="seconds")
    ecrire_json(DOSSIER / "test_scelle_resultats.json", resultats)
    journal.info("évaluation scellée terminée : %s", {k: v for k, v in resultats.items() if k.startswith("O")})


if __name__ == "__main__":
    main()
