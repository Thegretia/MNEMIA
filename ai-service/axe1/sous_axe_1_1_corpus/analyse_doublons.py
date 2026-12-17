"""Comparaison mesurée des signatures de doublons et choix du seuil (règle 2).

Pour chaque signature, on calcule la distance de toutes les paires, on
sépare les paires injectées (vérité du générateur) des autres et on mesure
l'écart entre la plus grande distance injectée et la plus petite distance
distincte. Une signature est utilisable si cet écart est positif ; le seuil est
alors le milieu de l'écart. Le texte de couverture est mis en cache pour
doublons.py.
"""

from __future__ import annotations

import math

import numpy as np

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from sous_axe_1_1_corpus.doublons import DISTANCES, METHODE_RETENUE, calculer_signatures, toutes_distances

journal = configurer_journal("analyse_doublons")


def main() -> None:
    config = charger_configuration()
    documents = lire_json(config.chemin("manifeste"), schema="documents")["documents"]
    verite = lire_json(config.chemin("caches") / "doublons_injectes_verite.json")
    paires_vraies = {tuple(sorted((v["doc_id"], v["source"]))) for v in verite}
    resultats = {}
    for methode in DISTANCES:
        signatures = calculer_signatures(methode, documents, config.racine_donnees)
        if methode == METHODE_RETENUE:
            ecrire_json(config.chemin("caches") / f"signatures_{methode}.json", signatures)
        distances = toutes_distances(methode, signatures)
        vraies = [d for p, d in distances.items() if p in paires_vraies]
        autres = np.array([d for p, d in distances.items() if p not in paires_vraies and math.isfinite(d)])
        max_vraie, min_autre = max(vraies), float(autres.min())
        separables = max_vraie < min_autre
        resultats[methode] = {
            "paires_injectees": len(vraies),
            "paires_distinctes_comparees": int(autres.size),
            "distances_injectees": sorted(round(d, 4) for d in vraies),
            "distance_max_injectee": round(max_vraie, 4),
            "distance_min_distincte": round(min_autre, 4),
            "distinctes_sous_max_injectee": int(np.sum(autres <= max_vraie)),
            "separables": separables,
            "seuil": round((max_vraie + min_autre) / 2, 4) if separables else None,
        }
        journal.info("%s : max injectée %.4f, min distincte %.4f", methode, max_vraie, min_autre)
    ecrire_json(RACINE_AXE1 / "resultats" / "1_1_corpus" / "analyse_doublons.json", resultats)


if __name__ == "__main__":
    main()
