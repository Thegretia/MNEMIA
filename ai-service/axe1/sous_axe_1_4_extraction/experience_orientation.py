"""Expérience de la règle 10 : remise à l'endroit des couvertures tournées par l'OSD de Tesseract.

40 couvertures de mémoires scannés du développement (graine globale + 2), sous les
rotations 0, 90, 180 et 270 degrés. Pour chaque image : rotation estimée, confiance,
rotation finale après correction au seuil fixé, temps CPU. Le seuil de confiance
(2,0) est fixé par la règle avant la mesure ; la courbe selon le seuil est descriptive.

Usage : ``python -m sous_axe_1_4_extraction.experience_orientation`` (exploration), puis
``python -m sous_axe_1_4_extraction.experience_orientation --confirmation`` (échantillon disjoint, graine + 3,
seuil 0,5 fixé par l'amendement de la règle 10).
"""

from __future__ import annotations

import argparse
import random
import time
from typing import Any

import numpy as np
from PIL import Image
from scipy.stats import binomtest

from commun.config import RACINE_AXE1, charger_configuration
from commun.corpus import charger_corpus, du_split
from commun.fichiers_json import ecrire_json
from commun.journalisation import configurer_journal
from commun.orientation import estimer_orientation, tourner

SEUIL_REGLE = 2.0
SEUIL_CONFIRMATION = 0.5
ANGLES = (0, 90, 180, 270)
TAILLE_ECHANTILLON = 40
SEUILS_DESCRIPTIFS = (0.0, 0.5, 1.0, 2.0, 3.0, 5.0)
SORTIE = RACINE_AXE1 / "resultats" / "1_4_extraction" / "orientation_osd.json"
SORTIE_CONFIRMATION = RACINE_AXE1 / "resultats" / "1_4_extraction" / "orientation_osd_confirmation.json"
journal = configurer_journal("experience_orientation")


def wilson(succes: int, n: int) -> list[float]:
    """Intervalle de Wilson à 95 %."""
    if n == 0:
        return [0.0, 1.0]
    ic = binomtest(succes, n).proportion_ci(confidence_level=0.95, method="wilson")
    return [float(ic.low), float(ic.high)]


def rotation_finale(angle_applique: int, rotation_estimee: int | None, confiance: float | None, seuil: float) -> int:
    """Angle résiduel (0 = page à l'endroit) après correction éventuelle.

    ``angle_applique`` est la rotation horaire subie par la page ; la correction tourne de ``rotation_estimee``
    dans le sens horaire si la confiance atteint le seuil.
    """
    correction = rotation_estimee if rotation_estimee is not None and confiance is not None and confiance >= seuil else 0
    return (angle_applique + correction) % 360


def bilan(mesures: list[dict[str, Any]], seuil: float) -> dict[str, Any]:
    tournees = [m for m in mesures if m["angle"] != 0]
    droites = [m for m in mesures if m["angle"] == 0]
    remises = sum(rotation_finale(m["angle"], m["rotation"], m["confiance"], seuil) == 0 for m in tournees)
    a_tort = sum(rotation_finale(0, m["rotation"], m["confiance"], seuil) != 0 for m in droites)
    return {
        "seuil": seuil,
        "tournees_remises": {
            "n": len(tournees),
            "succes": remises,
            "taux": remises / len(tournees),
            "wilson95": wilson(remises, len(tournees)),
        },
        "droites_tournees_a_tort": {
            "n": len(droites),
            "cas": a_tort,
            "taux": a_tort / len(droites),
            "wilson95": wilson(a_tort, len(droites)),
        },
    }


def tirer(candidats: list[Any], graine_globale: int, confirmation: bool) -> list[Any]:
    """Exploration : graine + 2. Confirmation : graine + 3, parmi les documents non tirés à l'exploration."""
    exploration = random.Random(graine_globale + 2).sample(candidats, TAILLE_ECHANTILLON)
    if not confirmation:
        return exploration
    vus = {d.doc_id for d in exploration}
    restants = [d for d in candidats if d.doc_id not in vus]
    return random.Random(graine_globale + 3).sample(restants, TAILLE_ECHANTILLON)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--confirmation", action="store_true")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    graine_globale = config.section("projet")["graine_globale"]
    graine = graine_globale + (3 if arguments.confirmation else 2)
    seuil = SEUIL_CONFIRMATION if arguments.confirmation else SEUIL_REGLE
    corpus = charger_corpus(config)
    documents = du_split(corpus, "entrainement") + du_split(corpus, "validation")
    candidats = sorted((d for d in documents if d.label == "memoire" and d.type_pdf == "scan"), key=lambda d: d.doc_id)
    echantillon = tirer(candidats, graine_globale, arguments.confirmation)
    mesures: list[dict[str, Any]] = []
    debut_total = time.perf_counter()
    for document in echantillon:
        with Image.open(document.page1) as page:
            droite = page.convert("L")
        for angle in ANGLES:
            # La page subit une rotation horaire de « angle » ; la correction attendue est 360 - angle.
            image = tourner(droite, angle)
            debut = time.process_time()
            orientation = estimer_orientation(image)
            duree = time.process_time() - debut
            mesures.append(
                {
                    "doc_id": document.doc_id,
                    "angle": angle,
                    "rotation": None if orientation is None else orientation.rotation,
                    "confiance": None if orientation is None else orientation.confiance,
                    "temps_cpu_s": round(duree, 4),
                }
            )
    temps = [m["temps_cpu_s"] for m in mesures]
    regle = bilan(mesures, seuil)
    a, b = regle["tournees_remises"], regle["droites_tournees_a_tort"]
    retenue = a["wilson95"][0] > 0.90 and b["wilson95"][1] < 0.10 and float(np.mean(temps)) < 2.0
    resultat = {
        "regle": "docs/regles_decision.md, section 10" + (", amendement (confirmation)" if arguments.confirmation else ""),
        "echantillon": "confirmation" if arguments.confirmation else "exploration",
        "documents": len(echantillon),
        "images": len(mesures),
        "graine": graine,
        "au_seuil_de_la_regle": regle,
        "temps_cpu_s_par_page": {"moyenne": float(np.mean(temps)), "max": float(np.max(temps))},
        "decision_regle": {"remise_a_l_endroit_retenue": bool(retenue)},
        "courbe_descriptive": [bilan(mesures, s) for s in SEUILS_DESCRIPTIFS],
        "sans_estimation": sum(m["rotation"] is None for m in mesures),
        "duree_reelle_s": round(time.perf_counter() - debut_total, 1),
        "mesures": mesures,
        "test_scelle_utilise": False,
    }
    ecrire_json(SORTIE_CONFIRMATION if arguments.confirmation else SORTIE, resultat)
    journal.info("remises %.3f %s ; à tort %.3f %s ; retenue : %s", a["taux"], a["wilson95"], b["taux"], b["wilson95"], retenue)


if __name__ == "__main__":
    main()
