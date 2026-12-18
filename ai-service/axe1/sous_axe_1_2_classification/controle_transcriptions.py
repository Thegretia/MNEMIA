"""Contrôle qualité des transcriptions qui entrent dans la branche texte (tâche J2 de KONO).

Le texte vu par le GRU (couche texte des PDF numériques, OCR des scans ;
cache ``textes_classification.json``) est comparé, document par document, à la
vérité du générateur (``corpus/transcriptions/<doc_id>.json``) sur les mêmes
deux premières pages, après le nettoyage du GRU (``normaliser_texte``) :

- CER et WER (distance d'édition rapportée à la vérité) ;
- part des mots de la vérité retrouvés ;
- mots discriminants (mémoire, présenté, encadreur...) présents dans la vérité mais perdus ;
- texte vide ou nettement plus court que la vérité (tronqué).

Verdict par document : « conforme » si au moins 95 % des mots de la vérité sont
retrouvés, aucun mot discriminant perdu, texte non vide et longueur ≥ 80 % de la
vérité ; sinon « à revoir ». Un CER > 5 % avec tous les mots retrouvés signale
un ordre de lecture différent (blocs côte à côte lus dans un autre ordre) : il
est noté, sans rendre le document non conforme. Tous les
documents du développement sont contrôlés ; un échantillon stratifié
(type de PDF × label, graine fixe) est extrait pour relecture humaine.

Usage : ``python -m sous_axe_1_2_classification.controle_transcriptions [--par-strate 12]``
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.metriques import taux_erreur_caracteres, taux_erreur_mots
from sous_axe_1_2_classification.donnees import PAGES_TEXTE
from sous_axe_1_2_classification.modeles import normaliser_texte
from sous_axe_1_2_classification.normalisation_gru import MOTS_PROTEGES

CER_MAX = 0.05
MOTS_RETROUVES_MIN = 0.95
LONGUEUR_MIN_RELATIVE = 0.8
GRAINE_ECHANTILLON = 20261217
DOSSIER = RACINE_AXE1 / "resultats" / "1_2_classification"
MOTS_DISCRIMINANTS = sorted({normaliser_texte(m) for m in MOTS_PROTEGES} - {"par"})
COLONNES = [
    "doc_id",
    "type_pdf",
    "label",
    "cer",
    "wer",
    "mots_retrouves",
    "longueur_relative",
    "mots_discriminants_perdus",
    "verdict",
    "motifs",
]


def verite_document(chemin: Path, pages: int = PAGES_TEXTE) -> str:
    pages_verite = lire_json(chemin)["pages"]
    return "\n".join(p["texte"] for p in sorted(pages_verite, key=lambda p: p["page"])[:pages])


def controler(verite: str, entree: str) -> dict[str, Any]:
    ref, hyp = normaliser_texte(verite), normaliser_texte(entree)
    mots_ref, mots_hyp = ref.split(), set(hyp.split())
    perdus = [m for m in MOTS_DISCRIMINANTS if m in set(mots_ref) and m not in mots_hyp]
    ligne: dict[str, Any] = {
        "cer": round(taux_erreur_caracteres(ref, hyp), 4),
        "wer": round(taux_erreur_mots(ref, hyp), 4),
        "mots_retrouves": round(sum(m in mots_hyp for m in mots_ref) / max(1, len(mots_ref)), 4),
        "longueur_relative": round(len(hyp) / max(1, len(ref)), 4),
        "mots_discriminants_perdus": " ".join(perdus),
    }
    motifs = []
    if not hyp:
        motifs.append("texte vide")
    if ligne["mots_retrouves"] < MOTS_RETROUVES_MIN:
        motifs.append(f"mots retrouvés {ligne['mots_retrouves']:.3f}")
    if perdus:
        motifs.append("mots discriminants perdus")
    if hyp and ligne["longueur_relative"] < LONGUEUR_MIN_RELATIVE:
        motifs.append("texte tronqué")
    ligne["verdict"] = "conforme" if not motifs else "à revoir"
    if ligne["cer"] > CER_MAX and ligne["mots_retrouves"] >= MOTS_RETROUVES_MIN:
        motifs.append("ordre de lecture différent (information)")
    ligne["motifs"] = " ; ".join(motifs)
    return ligne


def echantillon(lignes: list[dict[str, Any]], par_strate: int, graine: int = GRAINE_ECHANTILLON) -> list[dict[str, Any]]:
    generateur = np.random.default_rng(graine)
    choisis = []
    for strate in sorted({(ligne["type_pdf"], ligne["label"]) for ligne in lignes}):
        membres = sorted((ligne for ligne in lignes if (ligne["type_pdf"], ligne["label"]) == strate), key=lambda ligne: ligne["doc_id"])
        indices = generateur.choice(len(membres), size=min(par_strate, len(membres)), replace=False)
        choisis += [membres[i] for i in sorted(indices)]
    return choisis


def resumer(lignes: list[dict[str, Any]]) -> dict[str, Any]:
    def bloc(sous: list[dict[str, Any]]) -> dict[str, Any]:
        cer = np.array([ligne["cer"] for ligne in sous])
        return {
            "documents": len(sous),
            "conformes": sum(ligne["verdict"] == "conforme" for ligne in sous),
            "cer_moyen": float(cer.mean()),
            "cer_median": float(np.median(cer)),
            "cer_p90": float(np.percentile(cer, 90)),
            "mots_retrouves_moyen": float(np.mean([ligne["mots_retrouves"] for ligne in sous])),
            "motifs": dict(Counter(m.split(" 0")[0].split(" 1")[0] for ligne in sous for m in ligne["motifs"].split(" ; ") if m)),
        }

    return {
        "tous": bloc(lignes),
        "par_type": {
            t: bloc([ligne for ligne in lignes if ligne["type_pdf"] == t]) for t in sorted({ligne["type_pdf"] for ligne in lignes})
        },
        "mots_discriminants_perdus": dict(Counter(m for ligne in lignes for m in ligne["mots_discriminants_perdus"].split())),
        "regles": {
            "cer_max_ordre": CER_MAX,
            "mots_retrouves_min": MOTS_RETROUVES_MIN,
            "longueur_min_relative": LONGUEUR_MIN_RELATIVE,
            "mots_discriminants": MOTS_DISCRIMINANTS,
        },
    }


def ecrire_csv(chemin: Path, lignes: list[dict[str, Any]], colonnes: list[str]) -> None:
    with chemin.open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=colonnes, extrasaction="ignore", lineterminator="\n")
        ecrivain.writeheader()
        ecrivain.writerows(lignes)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--par-strate", type=int, default=12)
    arguments = analyseur.parse_args()
    config = charger_configuration()
    documents = lire_json(config.chemin("manifeste"))["documents"]
    textes = lire_json(config.chemin("caches") / "textes_classification.json")["textes"]
    lignes = []
    for document in documents:
        verite = verite_document(config.chemin("transcriptions") / f"{document['doc_id']}.json")
        lignes.append(
            {
                "doc_id": document["doc_id"],
                "type_pdf": document["type_pdf"],
                "label": document["label"],
                **controler(verite, textes[document["doc_id"]]),
            }
        )
    choisis = echantillon(lignes, arguments.par_strate)
    for ligne in choisis:
        ligne["extrait_entree"] = normaliser_texte(textes[ligne["doc_id"]])[:160]
    ecrire_csv(DOSSIER / "controle_transcriptions.csv", lignes, COLONNES)
    ecrire_csv(DOSSIER / "echantillon_transcriptions.csv", choisis, [*COLONNES, "extrait_entree", "relu_par", "accord"])
    resume = resumer(lignes) | {
        "echantillon": {"par_strate": arguments.par_strate, "graine": GRAINE_ECHANTILLON, "documents": len(choisis)}
    }
    ecrire_json(DOSSIER / "controle_transcriptions.json", resume)
    print(json.dumps({k: resume[k] for k in ("tous", "par_type")}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
