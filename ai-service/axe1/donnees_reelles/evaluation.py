"""Évaluation sur les vrais mémoires annotés : rappel (O1) et champs exacts (O3).

Usage : ``python -m donnees_reelles.evaluation --prive <dossier privé> --partie developpement``.

La partie « scelle » ne s'ouvre qu'une fois, avec le nom de la personne qui
l'autorise, et seulement si l'empreinte du lot recalculée depuis le
manifeste est celle publiée lors de l'inventaire. Seuls des agrégats sont
écrits ; aucune valeur de champ ne sort du dossier privé.

Deux exactitudes sont publiées. ``exactitude_globale`` compare des valeurs
ramenées à la même convention des deux côtés : dernière année (« 2023-2024 »
et « 2024 »), personnes sans titre ni grade et sans tenir compte de l'ordre
(les encadrants sont souvent sur deux colonnes), thème sans son libellé, apostrophes
et point final confondus (D23).
``exactitude_stricte`` garde l'égalité caractère à caractère d'avant v1.1.0 :
elle donnait toujours faux une année annotée « 2023-2024 ».
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import Configuration, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import champ_exact, taux_erreur_caracteres
from commun.statistiques import bootstrap_ic
from donnees_reelles.inventaire import SORTIE_PUBLIQUE, empreinte_lot
from sous_axe_1_4_extraction.normalisation_reelle import normaliser_annee, normaliser_personnes, normaliser_theme

CHAMPS_LISTES = {"auteurs", "encadrants"}
SIGNES_EQUIVALENTS = str.maketrans({"\u2019": "'", "\u2018": "'", "\u00b4": "'", "`": "'", "\u201c": '"', "\u201d": '"'})
REPONSES_OUI = {"oui", "o", "1", "vrai"}
REPONSES_NON = {"non", "n", "0", "faux"}
journal = configurer_journal("evaluation_reelle")


class OuvertureRefusee(RuntimeError):
    """Le lot scellé réel ne peut pas être ouvert."""


def valeur_annotee(champ: str, brut: str) -> str | list[str]:
    if champ in CHAMPS_LISTES:
        return [p.strip() for p in brut.split(";") if p.strip()]
    return brut.strip()


def forme_comparable(champ: str, valeur: str | list[str]) -> str | list[str]:
    """Valeur ramenée à la convention du catalogue, de la même façon pour la vérité et pour la prédiction."""
    if champ in CHAMPS_LISTES:
        personnes = valeur if isinstance(valeur, list) else [valeur]
        # À défaut de nom reconnu (« Dr K. »), la valeur d'origine est gardée : elle ne doit pas disparaître.
        propres = [normaliser_personnes(p) or [p] for p in personnes if p.strip()]
        return sorted(_signes(nom) for noms in propres for nom in noms)
    texte = " ".join(valeur) if isinstance(valeur, list) else valeur
    if champ == "annee":
        return normaliser_annee(texte) or texte
    return _signes(normaliser_theme(texte)) if champ == "theme" else texte


def _signes(texte: str) -> str:
    """Apostrophes et guillemets ramenés à une seule forme : l'OCR ne distingue pas « ’ » de « ' » de façon fiable."""
    return texte.translate(SIGNES_EQUIVALENTS).strip().rstrip(".")


def _texte(valeur: str | list[str]) -> str:
    return " ; ".join(valeur) if isinstance(valeur, list) else valeur


def lire_annotations(chemin: Path, partie: str) -> list[dict[str, str]]:
    with chemin.open(encoding="utf-8") as flux:
        lignes = [ligne for ligne in csv.DictReader(flux) if ligne["partie"] == partie]
    return [ligne for ligne in lignes if ligne["est_memoire"].strip().lower() in REPONSES_OUI | REPONSES_NON]


def verifier_ouverture(prive: Path, autorise_par: str | None) -> None:
    if not autorise_par:
        raise OuvertureRefusee("le lot scellé réel exige le nom de la personne qui autorise son ouverture")
    if (prive / "ouverture_scelle_reel.json").exists():
        raise OuvertureRefusee("le lot scellé réel a déjà été ouvert")
    publie = SORTIE_PUBLIQUE / "inventaire.json"
    if not publie.exists():
        raise OuvertureRefusee("aucune empreinte du lot scellé réel n'a été publiée")
    with (prive / "manifeste_prive.csv").open(encoding="utf-8") as flux:
        sha = [ligne["sha256"] for ligne in csv.DictReader(flux) if ligne["representant"] == "oui" and ligne["partie"] == "scelle"]
    if empreinte_lot(sha) != lire_json(publie)["empreinte_lot_scelle_reel"]:
        raise OuvertureRefusee("le lot scellé réel ne correspond plus à l'empreinte publiée")


def label(predictions: dict[str, dict[str, Any]], annotation: dict[str, str]) -> str:
    return str(predictions[annotation["doc_id"]]["prediction"]["classification"]["label_predit"])


def evaluer(annotations: list[dict[str, str]], predictions: dict[str, dict[str, Any]], champs: list[str], graine: int) -> dict[str, Any]:
    memoires = [a for a in annotations if a["est_memoire"].strip().lower() in REPONSES_OUI]
    detectes = np.array(
        [predictions[a["doc_id"]]["prediction"]["classification"]["label_predit"] == "memoire" for a in memoires], dtype=float
    )
    autres = [a for a in annotations if a not in memoires]
    faux_positifs = sum(label(predictions, a) == "memoire" for a in autres)
    exact = np.zeros((len(memoires), len(champs)))
    strict = np.zeros((len(memoires), len(champs)))
    cer = np.zeros((len(memoires), len(champs)))
    for i, annotation in enumerate(memoires):
        extraction = predictions[annotation["doc_id"]]["extraction"]
        for j, champ in enumerate(champs):
            verite = valeur_annotee(champ, annotation[champ])
            # Un mémoire classé « autre » n'a pas d'extraction : ses champs comptent comme faux.
            valeur = extraction["champs"][champ]["valeur"] if extraction else ([] if champ in CHAMPS_LISTES else "")
            strict[i, j] = champ_exact(verite, valeur)
            verite, valeur = forme_comparable(champ, verite), forme_comparable(champ, valeur)
            exact[i, j] = champ_exact(verite, valeur)
            cer[i, j] = min(1.0, taux_erreur_caracteres(_texte(verite), _texte(valeur)))
    resultat: dict[str, Any] = {"n_documents_annotes": len(annotations), "n_memoires": len(memoires), "n_autres": len(autres)}
    if memoires:
        resultat["rappel"] = {
            "valeur": float(detectes.mean()),
            "ic95_bootstrap": bootstrap_ic(lambda idx: float(detectes[idx].mean()), len(memoires), graine=graine),
        }
        resultat["exactitude_globale"] = {
            "valeur": float(exact.mean()),
            "n_champs": int(exact.size),
            "ic95_bootstrap_documents": bootstrap_ic(lambda idx: float(exact[idx].mean()), len(memoires), graine=graine),
        }
        resultat["exactitude_stricte"] = float(strict.mean())
        resultat["exactitude_par_champ"] = {c: float(exact[:, j].mean()) for j, c in enumerate(champs)}
        resultat["cer_moyen_par_champ"] = {c: float(cer[:, j].mean()) for j, c in enumerate(champs)}
    if autres:
        resultat["faux_positifs"] = {"nombre": int(faux_positifs), "sur": len(autres)}
    return resultat


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--prive", type=Path, required=True)
    analyseur.add_argument("--partie", choices=["developpement", "scelle"], required=True)
    analyseur.add_argument("--version", default="v1.1.0")
    analyseur.add_argument("--autorise-par", default=None)
    analyseur.add_argument("--publier", action="store_true")
    arguments = analyseur.parse_args()
    config: Configuration = charger_configuration()
    parametres = config.section("donnees_reelles")
    if arguments.partie == "scelle":
        verifier_ouverture(arguments.prive, arguments.autorise_par)
        ecrire_json(
            arguments.prive / "ouverture_scelle_reel.json",
            {
                "autorise_par": arguments.autorise_par,
                "version": arguments.version,
                "horodatage": datetime.now().isoformat(timespec="seconds"),
            },
        )
    sorties = lire_json(arguments.prive / "sorties" / f"predictions_{arguments.version}.json")["documents"]
    predictions = {s["prediction"]["doc_id"]: s for s in sorties}
    annotations = [
        a for a in lire_annotations(arguments.prive / "annotation_a_remplir.csv", arguments.partie) if a["doc_id"] in predictions
    ]
    resultat = {
        "partie": arguments.partie,
        "version": arguments.version,
        "champs": parametres["champs_evalues"],
        **evaluer(annotations, predictions, parametres["champs_evalues"], config.brute["projet"]["graine_globale"]),
    }
    ecrire_json(arguments.prive / f"evaluation_{arguments.partie}_{arguments.version}.json", resultat)
    if arguments.publier:
        ecrire_json(SORTIE_PUBLIQUE / f"evaluation_{arguments.partie}_{arguments.version}.json", resultat)
    journal.info("partie %s : %d mémoires annotés", arguments.partie, resultat["n_memoires"])


if __name__ == "__main__":
    main()
