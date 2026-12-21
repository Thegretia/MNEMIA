"""Gel d'une version : assemble les décisions mesurées et inscrit les candidats au registre.

Deux candidats sont inscrits : la configuration choisie par les règles de
décision et celle imposée par le plan (MobileNetV3 + GRU). Un candidat dont les
poids ne sont pas publiés pour la version n'est pas inscrit : le gel depuis un
clone neuf reste possible avec les seuls poids de `modeles_publies/`. La
promotion d'un candidat reste une décision humaine (registre.promouvoir).
"""

from __future__ import annotations

import argparse
from typing import Any

from commun.config import RACINE_AXE1, charger_configuration
from commun.fichiers_json import ecrire_json, lire_json
from commun.hachage import sha256_fichier
from commun.journalisation import configurer_journal
from integration_recette.boucle_controlee.registre import enregistrer_candidat
from sous_axe_1_3_detection.detecteurs import ZonesFixes
from sous_axe_1_3_detection.donnees_detection import charger_couvertures

RESULTATS = RACINE_AXE1 / "resultats"
journal = configurer_journal("figer_version")


def composants_detection(config: Any) -> dict[str, Any]:
    comparaison = lire_json(RESULTATS / "1_3_detection" / "comparaison_detecteurs.json")
    decision = comparaison["decision"]
    if decision["retenu"] == "yolov8n":
        graine = decision["yolo_graine_mediane"].removeprefix("yolov8n_graine_")
        relatif = f"yolo_runs/graine_{graine}/weights/last.pt"
        return {"methode": "yolov8n", "poids": relatif, "sha256": sha256_fichier(config.chemin("modeles") / relatif)}
    if decision["retenu"] == "zones_fixes":
        fixes = ZonesFixes()
        fixes.ajuster(charger_couvertures(config))
        return {"methode": "zones_fixes", "medianes": {k: v.tolist() for k, v in fixes.medianes.items()}}
    return {"methode": "heuristique"}


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--version", default="v0.5.0")
    arguments = analyseur.parse_args()
    config = charger_configuration()
    analyse = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")
    empreintes = lire_json(RESULTATS / "1_2_classification" / f"empreintes_poids_{arguments.version}.json")
    extraction = {
        "moteur": lire_json(RESULTATS / "1_4_extraction" / "comparaison_moteurs.json")["retenu"],
        "marge": lire_json(RESULTATS / "1_4_extraction" / "marge_recadrage.json")["retenue"],
        "pretraitement": lire_json(RESULTATS / "1_4_extraction" / "pretraitement_decision.json")["retenue"],
    }
    detection = composants_detection(config)
    lignes_sha = []
    inscrits = []
    for paire, suffixe in (("regle", ""), ("plan", "-plan")):
        bloc = analyse["fusion"][paire]
        manquants = [bloc[cle] for cle in ("image", "texte") if bloc[cle] not in empreintes]
        if manquants:
            # Poids absents de la version publiée : le candidat ne peut pas être rechargé, on ne l'inscrit pas.
            journal.warning("candidat %s non inscrit : poids non publiés pour %s", arguments.version + suffixe, ", ".join(manquants))
            continue
        classification = {
            "image": {
                "nom": bloc["image"],
                "dossier": f"{arguments.version}/classification/{bloc['image']}",
                "empreintes": empreintes[bloc["image"]],
            },
            "texte": {
                "nom": bloc["texte"],
                "dossier": f"{arguments.version}/classification/{bloc['texte']}",
                "empreintes": empreintes[bloc["texte"]],
            },
            "poids_image": bloc["poids_image"],
            "seuil": bloc["seuil"],
            "seuil_image_seule": bloc["seuil_image_seule"],
        }
        metriques = {"fusion_hors_pli": bloc["hors_pli_au_seuil"], "fusion_seuil_imbrique": bloc["seuil_imbrique"]}
        enregistrer_candidat(
            config.chemin_boucle("registre"),
            arguments.version + suffixe,
            {"classification": classification, "detection": detection, "extraction": extraction},
            metriques,
        )
        inscrits.append(arguments.version + suffixe)
    if not inscrits:
        raise SystemExit("aucun candidat inscrit : poids de la version absents des empreintes publiées")
    for nom, fichiers in sorted(empreintes.items()):
        for fichier, sha in sorted(fichiers.items()):
            lignes_sha.append(f"{sha}  {arguments.version}/classification/{nom}/{fichier}")
    if detection.get("sha256"):
        lignes_sha.append(f"{detection['sha256']}  {detection['poids']}")
    (RESULTATS / f"poids_{arguments.version}.sha256").write_text("\n".join(lignes_sha) + "\n", encoding="utf-8")
    ecrire_json(
        RESULTATS / f"version_{arguments.version}.json",
        {"detection": detection, "extraction": extraction, "classification": analyse["branches_retenues"]},
    )
    journal.info("candidats inscrits au registre : %s", ", ".join(inscrits))


if __name__ == "__main__":
    main()
