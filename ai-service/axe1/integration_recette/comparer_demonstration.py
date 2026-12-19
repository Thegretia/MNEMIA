"""Compare les sorties de la chaîne à la vérité du jeu de démonstration.

Affiche, document par document, le label attendu et prédit et les champs
exacts, puis les totaux, et écrit ``comparaison_demonstration.json`` dans le
dossier des sorties. Sert seulement à montrer les erreurs pendant la
démonstration : aucun réglage n'en dépend.

Usage : ``python -m integration_recette.comparer_demonstration --verite demo/pdf --sorties demo/sorties``.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import champ_exact
from integration_recette.jeu_demonstration import NOM_VERITE

CHAMPS = ("theme", "auteurs", "encadrants", "annee")
journal = configurer_journal("comparer_demonstration")


def comparer(verite: list[dict[str, Any]], predictions: list[dict[str, Any]], extraction: list[dict[str, Any]]) -> dict[str, Any]:
    """Compare label et champs document par document ; les documents absents des sorties comptent comme erreurs."""
    labels = {p["doc_id"]: p["classification"]["label_predit"] for p in predictions}
    champs = {e["doc_id"]: e["champs"] for e in extraction}
    lignes: list[dict[str, Any]] = []
    for doc in verite:
        doc_id = doc["doc_id"]
        ligne: dict[str, Any] = {"doc_id": doc_id, "attendu": doc["label"], "predit": labels.get(doc_id, "absent")}
        if doc["label"] == "memoire":
            extraits = champs.get(doc_id, {})
            ligne["champs_exacts"] = {c: bool(c in extraits and champ_exact(doc["champs"][c], extraits[c]["valeur"])) for c in CHAMPS}
        lignes.append(ligne)
    memoires = [li for li in lignes if li["attendu"] == "memoire"]
    n_champs = len(memoires) * len(CHAMPS)
    exacts = sum(sum(li["champs_exacts"].values()) for li in memoires)
    return {
        "documents": len(lignes),
        "labels_corrects": sum(li["attendu"] == li["predit"] for li in lignes),
        "memoires": len(memoires),
        "champs": n_champs,
        "champs_exacts": exacts,
        "par_document": lignes,
    }


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--verite", type=Path, required=True, help="dossier du jeu de démonstration")
    analyseur.add_argument("--sorties", type=Path, required=True, help="dossier des sorties de la chaîne")
    arguments = analyseur.parse_args()
    resultat = comparer(
        lire_json(arguments.verite / NOM_VERITE)["documents"],
        lire_json(arguments.sorties / "predictions.json")["documents"],
        lire_json(arguments.sorties / "extraction.json")["documents"],
    )
    for li in resultat["par_document"]:
        faux = [c for c, ok in li.get("champs_exacts", {}).items() if not ok]
        journal.info(
            "%s attendu %s, prédit %s%s",
            li["doc_id"],
            li["attendu"],
            li["predit"],
            f", champs faux : {', '.join(faux)}" if faux else "",
        )
    journal.info(
        "labels corrects : %d sur %d ; champs exacts : %d sur %d",
        resultat["labels_corrects"],
        resultat["documents"],
        resultat["champs_exacts"],
        resultat["champs"],
    )
    ecrire_json(arguments.sorties / "comparaison_demonstration.json", resultat)


if __name__ == "__main__":
    main()
