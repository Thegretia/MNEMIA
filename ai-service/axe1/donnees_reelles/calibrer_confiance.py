"""Calibre la confiance affichée par le service (``configs/confiance.yaml``) sur les vrais mémoires annotés.

Usage : ``python -m donnees_reelles.calibrer_confiance --predictions <p1.json> [<p2.json>] --annotation <csv> [--ecrire]``.

Les prédictions viennent de ``donnees_reelles.preannotation`` et restent privées, comme l'annotation. Seuls sortent les
coefficients et des agrégats. Régression logistique pénalisée, évaluée en laissant chaque document de côté à son tour :
un document ne sert jamais à juger la confiance de ses propres champs.
"""

from __future__ import annotations

import argparse
import csv
import itertools
from pathlib import Path
from typing import Any

import numpy as np
import yaml
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from commun.config import RACINE_AXE1
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from donnees_reelles.evaluation import champ_exact, forme_comparable, valeur_annotee
from mnemia_axe1.confiance import CHAMPS_CALIBRES, FICHIER, signaux, variables
from mnemia_axe1.resultat import CHAMPS, ZONES, _annee, _personnes, propre

SORTIE = RACINE_AXE1 / "resultats" / "donnees_reelles" / "calibration_confiance_v1.2.0.json"
REGULARISATION = 1.0
SEUIL_INCERTAIN = 0.8
BANDES = (0.0, 0.7, 0.8, 0.9, 1.0001)
journal = configurer_journal("calibrer_confiance")


def lignes(predictions: list[Path], annotation: Path) -> list[dict[str, Any]]:
    """Un enregistrement par champ de couverture rempli : variables, confiance de lecture, exactitude."""
    with annotation.open(encoding="utf-8") as flux:
        verite = {ligne["doc_id"]: ligne for ligne in csv.DictReader(flux)}
    sorties = []
    for chemin in predictions:
        for document in lire_json(chemin)["documents"]:
            extraction, doc_id = document["extraction"], document["prediction"]["doc_id"]
            if extraction is None or doc_id not in verite:
                continue
            boites = document["prediction"].get("detection", {}).get("boites", [])
            origines = {ZONES[b["classe"]]: b.get("ancrage") for b in boites}
            support = "native" if extraction["source"] == "natif" else "scan"
            for nom in CHAMPS_CALIBRES:
                source = CHAMPS[nom]
                champ = extraction["champs"][source]
                if not champ["valeur"]:
                    continue
                valeur: Any = propre(champ["valeur"]) if nom == "theme" else champ["valeur"]
                if nom == "year":
                    valeur = _annee(champ["valeur"])
                elif nom != "theme":
                    valeur = _personnes(champ["valeur"], champ["brut"])
                attendu = forme_comparable(source, valeur_annotee(source, verite[doc_id][source]))
                sorties.append(
                    {
                        "doc_id": doc_id,
                        "support": support,
                        "lecture": float(champ["confiance"]),
                        "x": variables(nom, support, champ["confiance"], origines.get(nom), len(signaux(nom, valeur))),
                        "exact": bool(champ_exact(attendu, forme_comparable(source, champ["valeur"]))),
                    }
                )
    return sorties


def erreur_calibration(confiances: np.ndarray, exacts: np.ndarray) -> float:
    """Écart moyen entre confiance annoncée et exactitude observée, par bande de confiance (ECE)."""
    total = 0.0
    for bas, haut in itertools.pairwise(BANDES):
        dedans = (confiances >= bas) & (confiances < haut)
        if dedans.any():
            total += dedans.mean() * abs(float(confiances[dedans].mean()) - float(exacts[dedans].mean()))
    return float(total)


def mesurer(confiances: np.ndarray, exacts: np.ndarray, seuil: float) -> dict[str, float]:
    return {
        "brier": round(float(np.mean((confiances - exacts) ** 2)), 4),
        "ece": round(erreur_calibration(confiances, exacts), 4),
        "auc": round(float(roc_auc_score(exacts, confiances)), 4),
        "erreurs_signalees": round(float((confiances[exacts == 0] < seuil).mean()), 4),
        "exacts_signales_a_tort": round(float((confiances[exacts == 1] < seuil).mean()), 4),
    }


def calibrer(enregistrements: list[dict[str, Any]]) -> tuple[dict[str, Any], dict[str, Any]]:
    noms = list(enregistrements[0]["x"])
    x = np.array([[e["x"][n] for n in noms] for e in enregistrements])
    y = np.array([e["exact"] for e in enregistrements], dtype=int)
    documents = np.array([e["doc_id"] for e in enregistrements])
    hors_document = np.zeros(len(y))
    for doc_id in np.unique(documents):
        dehors = documents != doc_id
        modele = LogisticRegression(C=REGULARISATION).fit(x[dehors], y[dehors])
        hors_document[~dehors] = modele.predict_proba(x[~dehors])[:, 1]
    final = LogisticRegression(C=REGULARISATION).fit(x, y)
    lecture = np.array([e["lecture"] for e in enregistrements])
    rapport = {
        "documents": len(np.unique(documents)),
        "champs_remplis": len(y),
        "exacts": int(y.sum()),
        "validation": "un document laissé de côté à la fois",
        "seuil_incertain": SEUIL_INCERTAIN,
        "confiance_de_lecture_seuil_0_7": mesurer(lecture, y, 0.7),
        "confiance_calibree": mesurer(hors_document, y, SEUIL_INCERTAIN),
        "par_support": {
            s: {
                "champs": int((m := np.array([e["support"] == s for e in enregistrements])).sum()),
                "exactitude": round(float(y[m].mean()), 4),
                "confiance_de_lecture_moyenne": round(float(lecture[m].mean()), 4),
                "confiance_calibree_moyenne": round(float(hors_document[m].mean()), 4),
            }
            for s in ("native", "scan")
        },
    }
    coefficients = {n: round(float(c), 4) for n, c in zip(noms, final.coef_[0], strict=True)}
    return {"constante": round(float(final.intercept_[0]), 4), "coefficients": coefficients}, rapport


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--predictions", type=Path, nargs="+", required=True)
    analyseur.add_argument("--annotation", type=Path, required=True)
    analyseur.add_argument("--ecrire", action="store_true", help="met à jour configs/confiance.yaml et le rapport agrégé")
    arguments = analyseur.parse_args()
    modele, rapport = calibrer(lignes(arguments.predictions, arguments.annotation))
    journal.info("%s", rapport)
    if arguments.ecrire:
        entete = "".join(ligne for ligne in FICHIER.read_text(encoding="utf-8").splitlines(keepends=True) if ligne.startswith("#"))
        actuel = yaml.safe_load(FICHIER.read_text(encoding="utf-8"))
        contenu = {"seuil_incertain": SEUIL_INCERTAIN, **modele, "resume": actuel["resume"]}
        FICHIER.write_text(entete + yaml.safe_dump(contenu, allow_unicode=True, sort_keys=False), encoding="utf-8")
        ecrire_json(SORTIE, rapport)


if __name__ == "__main__":
    main()
