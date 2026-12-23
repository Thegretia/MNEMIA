"""Compare plusieurs versions sur les mêmes vrais documents annotés, avec une moitié de réglage et une moitié de contrôle.

Les règles d'une nouvelle version s'écrivent en lisant les erreurs de la moitié « reglage » ; la moitié « controle » n'est
mesurée qu'une fois le code figé dans un commit (décision D23). Sans cette séparation, une règle écrite pour les
documents qui la mesurent paraît meilleure qu'elle n'est.

Usage, depuis ``ai-service/axe1`` :
    python -m donnees_reelles.comparer_versions --prive <dossier privé> \
        --version v1.1.0=sorties/predictions_v1.1.0.json --version v1.2.0=sorties/predictions_v1.2.0.json --sortie bilan.json

Seuls des agrégats sont écrits : ni nom, ni identifiant.
"""

from __future__ import annotations

import argparse
import csv
import random
from collections import defaultdict
from itertools import pairwise
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.metriques import champ_exact
from commun.statistiques import bootstrap_ic, mcnemar_exact
from donnees_reelles.evaluation import REPONSES_OUI, forme_comparable, valeur_annotee

GRAINE_MOITIES = 20261222


def repartir(annotations: list[dict[str, str]], types: dict[str, str], graine: int = GRAINE_MOITIES) -> dict[str, str]:
    """{doc_id : reglage | controle}, tirage stratifié par type de PDF et par présence d'une couverture."""
    generateur = random.Random(graine)
    strates: dict[tuple[str, bool], list[str]] = defaultdict(list)
    for a in annotations:
        strates[(types.get(a["doc_id"], ""), bool(a["theme"].strip()))].append(a["doc_id"])
    parties: dict[str, str] = {}
    for cle in sorted(strates):
        documents = sorted(strates[cle])
        generateur.shuffle(documents)
        parties.update({d: ("reglage" if rang % 2 == 0 else "controle") for rang, d in enumerate(documents)})
    return parties


def matrice(annotations: list[dict[str, str]], predictions: dict[str, dict[str, Any]], champs: list[str]) -> np.ndarray:
    """Documents x champs : 1 si le champ est exact. Un document absent ou classé « autre » compte comme faux."""
    exact = np.zeros((len(annotations), len(champs)))
    for i, a in enumerate(annotations):
        extraction = (predictions.get(a["doc_id"]) or {}).get("extraction")
        if not extraction:
            continue
        for j, champ in enumerate(champs):
            verite = forme_comparable(champ, valeur_annotee(champ, a[champ]))
            exact[i, j] = champ_exact(verite, forme_comparable(champ, extraction["champs"][champ]["valeur"]))
    return exact


def resumer(exact: np.ndarray, champs: list[str], couverture: np.ndarray) -> dict[str, Any]:
    return {
        "documents": len(exact),
        "champs_exacts": round(float(exact.mean()), 4),
        "ic95_bootstrap_documents": [round(b, 4) for b in bootstrap_ic(lambda idx: float(exact[idx].mean()), len(exact), graine=20261216)],
        "par_champ": {c: round(float(exact[:, j].mean()), 4) for j, c in enumerate(champs)},
        "documents_avec_couverture": int(couverture.sum()),
        "champs_exacts_avec_couverture": round(float(exact[couverture].mean()), 4) if couverture.any() else None,
    }


def comparer(
    annotations: list[dict[str, str]], parties: dict[str, str], sorties: dict[str, dict[str, dict[str, Any]]], champs: list[str]
) -> dict[str, Any]:
    couverture = np.array([bool(a["theme"].strip()) for a in annotations])
    masques = {p: np.array([parties[a["doc_id"]] == p for a in annotations]) for p in ("reglage", "controle")}
    exacts = {version: matrice(annotations, predictions, champs) for version, predictions in sorties.items()}
    bilan: dict[str, Any] = {"n_memoires": len(annotations), "champs": champs, "versions": {}, "mcnemar_controle": {}}
    for version, exact in exacts.items():
        bilan["versions"][version] = {p: resumer(exact[m], champs, couverture[m]) for p, m in masques.items()}
        temps = [s["temps_cpu_s"] / min(2, s["nb_pages"]) for s in sorties[version].values()]
        bilan["versions"][version]["temps_cpu_s_par_page_lue"] = {
            "moyenne": round(float(np.mean(temps)), 3),
            "maximum": round(float(np.max(temps)), 3),
        }
    noms = list(exacts)
    for ancienne, nouvelle in pairwise(noms):
        gauche, droite = (list(exacts[n][masques["controle"]].flatten() > 0) for n in (nouvelle, ancienne))
        gagnes, perdus, p = mcnemar_exact(gauche, droite)
        bilan["mcnemar_controle"][f"{nouvelle} contre {ancienne}"] = {"champs_gagnes": gagnes, "champs_perdus": perdus, "p": p}
    return bilan


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--prive", type=Path, required=True)
    analyseur.add_argument("--version", action="append", required=True, help="nom=chemin des prédictions, relatif au dossier privé")
    analyseur.add_argument("--sortie", type=Path, required=True)
    a = analyseur.parse_args()
    with (a.prive / "annotation_a_remplir.csv").open(encoding="utf-8") as flux:
        annotations = [
            x for x in csv.DictReader(flux) if x["partie"] == "developpement" and x["est_memoire"].strip().lower() in REPONSES_OUI
        ]
    sorties = {}
    for couple in a.version:
        nom, chemin = couple.split("=", 1)
        sorties[nom] = {s["prediction"]["doc_id"]: s for s in lire_json(a.prive / chemin)["documents"]}
    fichier = a.prive / "moities.json"
    if not fichier.exists():
        premiere = next(iter(sorties.values()))
        ecrire_json(fichier, repartir(annotations, {i: s["type_pdf"] for i, s in premiere.items()}))
    champs = charger_configuration().section("donnees_reelles")["champs_evalues"]
    ecrire_json(a.sortie, comparer(annotations, lire_json(fichier), sorties, champs))


if __name__ == "__main__":
    main()
