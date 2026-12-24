"""Évaluation unique du test scellé, réservée au jour de recette.

Garde-fous : date du jour (fuseau Africa/Douala) au moins égale à la date
d'ouverture configurée, nom du responsable technique qui autorise, version
figée du registre, empreinte SHA-256 de l'archive identique à celle publiée
dans le dépôt, et absence d'ouverture antérieure. L'ouverture est journalisée
avant toute lecture du contenu.

Les sorties de la chaîne sont copiées dans le dossier privé avant le calcul des
métriques : une panne de calcul ne perd pas l'unique ouverture. ``catalogue.csv``
du test est publié dans ``resultats/recette/catalogue_test_scelle.csv`` (corpus
synthétique, noms inventés). Un document que la chaîne n'a pas pu lire compte
comme non reconnu.

La procédure complète se répète sans risque, sur des documents de développement,
avec ``python -m integration_recette.repetition_generale``.
"""

from __future__ import annotations

import argparse
import tarfile
import tempfile
from dataclasses import replace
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
NOM_CATALOGUE = "catalogue_test_scelle.csv"
CHAMPS = ["theme", "auteurs", "encadrants", "annee", "resume"]
journal = configurer_journal("test_scelle")


def verifier_garde_fous(
    config: Configuration, autorise_par: str, aujourd_hui: date, version: str, empreinte: Path = FICHIER_EMPREINTE_PUBLIEE
) -> Path:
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
    publiee = empreinte.read_text(encoding="utf-8").split()[0]
    if sha256_fichier(archive) != publiee:
        raise RuntimeError("empreinte de l'archive différente de celle publiée : évaluation refusée")
    return archive


def _map_reechantillonnee(couvertures: list[Couverture], boites: dict[str, list[dict[str, Any]]], indices: np.ndarray) -> float:
    tirees = [replace(couvertures[i], doc_id=f"{rang}_{couvertures[i].doc_id}") for rang, i in enumerate(indices)]
    return map_50(tirees, {c.doc_id: boites[c.doc_id.split("_", 1)[1]] for c in tirees})[0]


def evaluer(sortie: Path, extrait: Path) -> dict[str, Any]:
    documents = {d["doc_id"]: d for d in lire_json(extrait / "manifest" / "documents.json")["documents"]}
    annotations = {a["doc_id"]: a for a in lire_json(extrait / "manifest" / "annotations.json")["annotations"]}
    predictions = {p["doc_id"]: p for p in lire_json(sortie / "predictions.json")["documents"]}
    extractions = {e["doc_id"]: e for e in lire_json(sortie / "extraction.json")["documents"]}
    temps = lire_json(sortie / "temps.json")
    ids = sorted(documents)
    y = np.array([int(documents[i]["label"] == "memoire") for i in ids])
    # Document illisible : absent de predictions.json, donc non reconnu comme mémoire.
    p = np.array([int(i in predictions and predictions[i]["classification"]["label_predit"] == "memoire") for i in ids])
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
    boites = {i: predictions.get(i, {}).get("detection", {}).get("boites", []) for i in memoires}
    o2, o2_classes = map_50(couvertures, boites)
    # Rééchantillonnage des mémoires : chaque tirage est un document distinct, même s'il est tiré deux fois.
    ic_o2 = bootstrap_ic(lambda idx: _map_reechantillonnee(couvertures, boites, idx), len(memoires), repetitions=1000)
    # Mémoire non reconnu : ses cinq champs comptent comme faux.
    corrects = np.array(
        [
            [i in extractions and champ_exact(annotations[i]["champs"][c], extractions[i]["champs"][c]["valeur"]) for c in CHAMPS]
            for i in memoires
        ],
        dtype=float,
    )
    par_page = [t["temps_cpu_s"] / t["nb_pages"] for t in temps]
    return {
        "n_documents": len(ids),
        "n_memoires": len(memoires),
        "n_non_traites": len(set(ids) - set(predictions)),
        "O1_classification": o1,
        "O2_detection": {
            "map50": o2,
            "ic95_bootstrap_documents": ic_o2,
            "ap50_par_classe": o2_classes,
            "remarque": "une boîte par classe en sortie du pipeline",
        },
        "O3_extraction": {
            "exactitude": float(corrects.mean()),
            "ic95_bootstrap_documents": bootstrap_ic(lambda idx: float(corrects[idx].mean()), len(memoires)),
            "exactitude_par_champ": {c: float(corrects[:, j].mean()) for j, c in enumerate(CHAMPS)},
            "n_champs": int(corrects.size),
        },
        "O5_temps": {
            "moyenne_s_par_page": float(np.mean(par_page)),
            "ecart_type_s_par_page": float(np.std(par_page, ddof=1)) if len(par_page) > 1 else 0.0,
            "max_s_par_page": float(np.max(par_page)),
            "n_documents": len(par_page),
        },
    }


def conserver_sorties(config: Configuration, sortie: Path, extrait: Path, version: str) -> Path:
    """Garde, dans le dossier privé du scellé, les prédictions du test et sa vérité, pour les analyses qui
    suivent l'unique ouverture (recette O1 de la fusion figée) sans rouvrir l'archive."""
    dossier = config.chemin("scelle") / f"evaluation_{version}"
    dossier.mkdir(parents=True, exist_ok=True)
    for nom in ("predictions.json", "extraction.json", "temps.json", "catalogue.csv", "erreurs.json"):
        if (sortie / nom).is_file():
            (dossier / nom).write_bytes((sortie / nom).read_bytes())
    for nom in ("documents.json", "annotations.json"):
        if (extrait / "manifest" / nom).is_file():
            (dossier / nom).write_bytes((extrait / "manifest" / nom).read_bytes())
    return dossier


def ouvrir(
    config: Configuration,
    autorise_par: str,
    version: str,
    maintenant: datetime,
    empreinte: Path = FICHIER_EMPREINTE_PUBLIEE,
    dossier_resultats: Path = DOSSIER,
) -> dict[str, Any]:
    """Garde-fous, journal, exécution de la chaîne, copie des sorties, puis métriques. Ne s'exécute qu'une fois."""
    archive = verifier_garde_fous(config, autorise_par, maintenant.date(), version, empreinte)
    trace = {"date": maintenant.isoformat(timespec="seconds"), "autorise_par": autorise_par, "version": version}
    ecrire_json(config.chemin("scelle") / "journal_ouverture.json", {**trace, "sha256": sha256_fichier(archive)})
    with tempfile.TemporaryDirectory() as dossier:
        extrait = Path(dossier) / "test"
        with tarfile.open(archive) as tar:
            tar.extractall(extrait, filter="data")
        sortie = Path(dossier) / "sorties"
        pdfs = sorted((extrait / config.brute["chemins"]["pdf"]).glob("*.pdf"))
        executer(pdfs, sortie, config, version, alimenter_file=False)
        conserver_sorties(config, sortie, extrait, version)
        dossier_resultats.mkdir(parents=True, exist_ok=True)
        (dossier_resultats / NOM_CATALOGUE).write_bytes((sortie / "catalogue.csv").read_bytes())
        resultats = {**evaluer(sortie, extrait), "version": version, "autorise_par": autorise_par, "date": trace["date"]}
    ecrire_json(dossier_resultats / "test_scelle_resultats.json", resultats)
    return resultats


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--autorise-par", required=True, help="nom du responsable technique")
    analyseur.add_argument("--version", required=True, help="version figée du registre")
    arguments = analyseur.parse_args()
    resultats = ouvrir(charger_configuration(), arguments.autorise_par, arguments.version, datetime.now(FUSEAU))
    journal.info("évaluation scellée terminée : %s", {k: v for k, v in resultats.items() if k.startswith("O")})


if __name__ == "__main__":
    main()
