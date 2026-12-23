"""Test des crops sur les champs natifs : que devient le texte quand la boîte du détecteur est imparfaite ? (J3 de FOUODJI)

Deux jeux de boîtes, lus par ``extraire_natif`` (la fonction de la chaîne, marge de recadrage comprise) sur les
PDF numériques du pli de validation :

- ``simulees`` : la boîte vraie, puis déformée (décalée, trop serrée, trop large, non détectée) ;
- ``detecteur`` : les boîtes réellement prédites (``predictions_validation_<détecteur>.json``), filtrées comme
  dans le pipeline (une par classe, la plus confiante au-dessus du seuil).

Verdict par zone : ``ok``, ``tronque``, ``trop_large``, ``vide`` ou ``faux`` (comparaison sans accents ni casse).

Usage, depuis ``ai-service/axe1`` (MNEMIA_AXE1_DONNEES défini) :
    python -m sous_axe_1_4_extraction.tester_crops_natifs [--detecteurs heuristique yolov8n_graine_11]
Sortie : ``resultats/1_4_extraction/crops_natifs.json`` (effectifs, corpus synthétique).
"""

from __future__ import annotations

import argparse
import re
import unicodedata
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.corpus import DocumentCorpus, charger_corpus, du_split
from commun.fichiers_json import ecrire_json, lire_json
from sous_axe_1_3_detection.detecteurs import meilleure_par_classe
from sous_axe_1_4_extraction.extraire import CHAMP_PAR_ZONE, ParametresExtraction, extraire_natif

Boite = dict[str, Any]
VERDICTS = ("ok", "tronque", "trop_large", "vide", "faux")
RESULTATS = RACINE_AXE1 / "resultats"


def _deformer(boite: Boite, dx0: float, dy0: float, dx1: float, dy1: float) -> Boite:
    return {**boite, "x0": boite["x0"] + dx0, "y0": boite["y0"] + dy0, "x1": boite["x1"] + dx1, "y1": boite["y1"] + dy1}


# Déformations du rapport du 19/12, en part de la page ou de la boîte : (boîte, largeur, hauteur de page) -> boîte.
CAS: dict[str, Callable[[Boite, float, float], Boite]] = {
    "parfait": lambda b, w, h: b,
    "decale_leger": lambda b, w, h: _deformer(b, 0.01 * w, 0.004 * h, 0.01 * w, 0.004 * h),
    "trop_serre": lambda b, w, h: _deformer(b, 0.3 * (b["x1"] - b["x0"]), 0, -0.3 * (b["x1"] - b["x0"]), 0),
    "trop_large": lambda b, w, h: _deformer(b, 0, -0.09 * h, 0, 0.09 * h),
}


def cle(valeur: str | list[str]) -> str:
    """Texte comparable : sans accents, casse, ponctuation ni espaces multiples."""
    texte = " ".join(valeur) if isinstance(valeur, list) else valeur
    texte = "".join(c for c in unicodedata.normalize("NFKD", texte.lower()) if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texte).split())


def verdict(attendu: str | list[str], lu: str | list[str]) -> str:
    a, b = cle(attendu), cle(lu)
    if a == b:
        return "ok"
    if not b:
        return "vide"
    if a and a in b:
        return "trop_large"
    if b in a:
        return "tronque"
    return "faux"


def evaluer(documents: list[DocumentCorpus], boites: Callable[[DocumentCorpus], list[Boite]], p: ParametresExtraction) -> dict[str, Any]:
    """Effectifs des verdicts, au total et par zone, pour un jeu de boîtes."""
    par_zone: dict[str, Counter[str]] = {zone: Counter() for zone in CHAMP_PAR_ZONE}
    for document in documents:
        zones = [b for b in boites(document) if b["x1"] > b["x0"] and b["y1"] > b["y0"]]
        champs = extraire_natif(document.pdf, zones, p)
        for zone, champ in CHAMP_PAR_ZONE.items():
            par_zone[zone][verdict(document.champs[champ], champs[champ]["valeur"])] += 1
    total = sum(par_zone.values(), Counter())
    n = sum(total.values())
    return {
        "zones": n,
        "part_ok": round(total["ok"] / n, 4) if n else 0.0,
        "verdicts": {v: total[v] for v in VERDICTS},
        "par_zone": {zone: {v: c[v] for v in VERDICTS} for zone, c in par_zone.items()},
    }


def parametres(config: Configuration) -> ParametresExtraction:
    extraction = config.section("extraction")
    return ParametresExtraction(config.section("corpus")["dpi_rendu"], extraction["dpi_ocr"], 0.005, "fond", 1)


def tester(config: Configuration, detecteurs: list[str], predictions: Path) -> dict[str, Any]:
    documents = [d for d in du_split(charger_corpus(config), "validation") if d.label == "memoire" and d.type_pdf == "numerique"]
    p = parametres(config)
    seuil = config.section("detection")["seuil_confiance"]
    simulees = {
        nom: evaluer(documents, lambda d, f=deforme: [f(b, d.largeur, d.hauteur) for b in d.boites], p)  # type: ignore[misc]
        for nom, deforme in CAS.items()
    }
    simulees["non_detectee"] = evaluer(documents, lambda d: [], p)
    reelles = {}
    for nom in detecteurs:
        lues = lire_json(predictions / f"predictions_validation_{nom}.json")
        reelles[nom] = evaluer(documents, lambda d, lues=lues: meilleure_par_classe(lues.get(d.doc_id, []), seuil), p)  # type: ignore[misc]
    return {"documents": len(documents), "marge_crop": p.marge_crop, "boites_simulees": simulees, "boites_du_detecteur": reelles}


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--detecteurs", nargs="*", default=["heuristique", "yolov8n_graine_11"])
    analyseur.add_argument("--sortie", type=Path, default=RESULTATS / "1_4_extraction" / "crops_natifs.json")
    arguments = analyseur.parse_args(argv)
    bilan = tester(charger_configuration(), arguments.detecteurs, RESULTATS / "1_3_detection")
    ecrire_json(arguments.sortie, bilan)
    for groupe in ("boites_simulees", "boites_du_detecteur"):
        for nom, r in bilan[groupe].items():
            print(f"{nom:<20} ok {r['part_ok']:.3f}  {r['verdicts']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
