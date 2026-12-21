"""Comparaison des détecteurs de zones (règle 6) sur le pli de validation du développement.

Les méthodes déterministes sont aussi mesurées sur les 5 plis pour estimer la
variabilité entre plis. YOLOv8n est entraîné avec 3 graines sur les plis 1 à 4
et évalué sur le pli 0. Les différences de mAP sont accompagnées d'un
intervalle bootstrap apparié sur les images.
"""

from __future__ import annotations

import argparse
import os
import time
from pathlib import Path
from typing import Any

import numpy as np

from commun.config import RACINE_AXE1, Configuration, charger_configuration
from commun.contrats import CLASSES_ZONES
from commun.fichiers_json import ecrire_json, lire_json
from commun.journalisation import configurer_journal
from commun.metriques import precision_moyenne
from commun.statistiques import resumer
from sous_axe_1_3_detection.detecteurs import DetecteurYOLO, HeuristiqueMiseEnPage, ZonesFixes
from sous_axe_1_3_detection.donnees_detection import Couverture, charger_couvertures, exporter_yolo

DOSSIER = RACINE_AXE1 / "resultats" / "1_3_detection"
journal = configurer_journal("experiences_detection")
Predictions = dict[str, list[dict[str, Any]]]


def map_50(couvertures: list[Couverture], predictions: Predictions, seuil_iou: float = 0.5) -> tuple[float, dict[str, float]]:
    par_classe = {}
    for classe in CLASSES_ZONES:
        verites = {c.doc_id: [[b["x0"], b["y0"], b["x1"], b["y1"]] for b in c.boites if b["classe"] == classe] for c in couvertures}
        preds = [
            (c.doc_id, float(b.get("confiance", 1.0)), [b["x0"], b["y0"], b["x1"], b["y1"]])
            for c in couvertures
            for b in predictions.get(c.doc_id, [])
            if b["classe"] == classe
        ]
        par_classe[classe] = precision_moyenne(verites, preds, seuil_iou)
    valeurs = [v for v in par_classe.values() if not np.isnan(v)]
    return float(np.mean(valeurs)), par_classe


def bootstrap_map(couvertures: list[Couverture], a: Predictions, repetitions: int = 2000, graine: int = 0) -> list[float]:
    """Intervalle percentile à 95 % de la mAP d'une méthode, images rééchantillonnées avec remise."""
    generateur = np.random.default_rng(graine)
    valeurs = []
    n = len(couvertures)
    for _ in range(repetitions):
        echantillon, pa = [], {}
        for k, i in enumerate(generateur.integers(0, n, size=n)):
            c = couvertures[i]
            cle = f"{c.doc_id}#{k}"
            echantillon.append(Couverture(cle, c.image, c.largeur, c.hauteur, c.type_pdf, c.fichier_pdf, c.pli, c.boites))
            pa[cle] = a.get(c.doc_id, [])
        valeurs.append(map_50(echantillon, pa)[0])
    return [float(np.quantile(valeurs, 0.025)), float(np.quantile(valeurs, 0.975))]


def bootstrap_difference(
    couvertures: list[Couverture], a: Predictions, b: Predictions, repetitions: int = 2000, graine: int = 0
) -> dict[str, float]:
    """Intervalle percentile à 95 % de mAP(a) - mAP(b), images rééchantillonnées avec remise."""
    generateur = np.random.default_rng(graine)
    differences = []
    n = len(couvertures)
    for _ in range(repetitions):
        tirage = generateur.integers(0, n, size=n)
        # Les doublons d'un tirage reçoivent des identifiants distincts pour rester appariés.
        echantillon, pa, pb = [], {}, {}
        for k, i in enumerate(tirage):
            c = couvertures[i]
            cle = f"{c.doc_id}#{k}"
            echantillon.append(Couverture(cle, c.image, c.largeur, c.hauteur, c.type_pdf, c.fichier_pdf, c.pli, c.boites))
            pa[cle] = a.get(c.doc_id, [])
            pb[cle] = b.get(c.doc_id, [])
        differences.append(map_50(echantillon, pa)[0] - map_50(echantillon, pb)[0])
    return {
        "difference": map_50(couvertures, a)[0] - map_50(couvertures, b)[0],
        "ic_bas": float(np.quantile(differences, 0.025)),
        "ic_haut": float(np.quantile(differences, 0.975)),
        "repetitions": repetitions,
    }


def entrainer_yolo(config: Configuration, couvertures: list[Couverture], graine: int, pli_validation: int = 0) -> Path:
    """Affine YOLOv8n depuis les poids COCO ; paramètres par défaut d'Ultralytics hors taille d'image et époques.

    La validation interne d'Ultralytics est désactivée et le dernier checkpoint
    est conservé : ``best.pt`` serait choisi sur le pli de validation, ce qui
    biaiserait la mesure faite sur ce même pli.
    """
    os.environ.setdefault("YOLO_OFFLINE", "1")
    from ultralytics import YOLO, settings

    settings.update({"sync": False})
    p = config.section("detection")
    yaml = exporter_yolo(couvertures, pli_validation, config.chemin("yolo"))
    projet = config.chemin("modeles") / "yolo_runs"
    nom = f"graine_{graine}"
    poids = projet / nom / "weights" / "last.pt"
    if poids.exists():
        return poids
    modele = YOLO(str(config.chemin("modeles") / "pretrained" / "yolov8n.pt"))
    modele.train(
        data=str(yaml),
        epochs=p["epoques_yolo"],
        imgsz=p["taille_image_yolo"],
        seed=graine,
        deterministic=True,
        # Entraînement sur CPU par défaut (protocole D8) ; MNEMIA_YOLO_PERIPHERIQUE=0 l'envoie sur le premier GPU (Colab).
        device=os.environ.get("MNEMIA_YOLO_PERIPHERIQUE", "cpu"),
        workers=2,
        batch=16,
        project=str(projet),
        name=nom,
        exist_ok=True,
        plots=False,
        verbose=False,
        val=False,
    )
    return poids


def predire(detecteur: Any, couvertures: list[Couverture]) -> tuple[Predictions, float]:
    debut = time.process_time()
    predictions = {c.doc_id: detecteur.predire(c) for c in couvertures}
    return predictions, (time.process_time() - debut) / max(len(couvertures), 1)


def main() -> None:
    analyseur = argparse.ArgumentParser(description=__doc__)
    analyseur.add_argument("--sans-yolo", action="store_true")
    analyseur.add_argument(
        "--entrainer-graine", type=int, default=None, help="entraîne seulement cette graine, pour lancer les graines en parallèle"
    )
    arguments = analyseur.parse_args()
    config = charger_configuration()
    p = config.section("detection")
    couvertures = charger_couvertures(config)
    DOSSIER.mkdir(parents=True, exist_ok=True)
    if arguments.entrainer_graine is not None:
        debut = time.perf_counter()
        entrainer_yolo(config, couvertures, arguments.entrainer_graine)
        trace = {"graine": arguments.entrainer_graine, "duree_s": round(time.perf_counter() - debut, 1)}
        ecrire_json(DOSSIER / f"entrainement_yolo_graine_{arguments.entrainer_graine}.json", trace)
        return
    resultats: dict[str, Any] = {"n_validation": 0, "methodes": {}, "plis": {}, "comparaisons": {}}

    heuristique = HeuristiqueMiseEnPage(config.section("corpus")["dpi_rendu"])
    plis = sorted({c.pli for c in couvertures})
    predictions_heuristique: Predictions = {}
    temps_heuristique = []
    for pli in plis:
        evaluation = [c for c in couvertures if c.pli == pli]
        preds, temps = predire(heuristique, evaluation)
        predictions_heuristique.update(preds)
        temps_heuristique.append(temps)
        fixes = ZonesFixes()
        fixes.ajuster([c for c in couvertures if c.pli != pli])
        preds_fixes, _ = predire(fixes, evaluation)
        resultats["plis"][str(pli)] = {
            "n": len(evaluation),
            "zones_fixes": map_50(evaluation, preds_fixes)[0],
            "heuristique": map_50(evaluation, preds)[0],
        }
    for methode in ("zones_fixes", "heuristique"):
        resultats["methodes"][methode + "_5_plis"] = resumer([resultats["plis"][str(k)][methode] for k in plis]).__dict__

    validation = [c for c in couvertures if c.pli == 0]
    entrainement = [c for c in couvertures if c.pli != 0]
    resultats["n_validation"] = len(validation)
    resultats["n_entrainement"] = len(entrainement)
    fixes = ZonesFixes()
    fixes.ajuster(entrainement)
    candidates: dict[str, Predictions] = {}
    candidates["zones_fixes"], temps_fixes = predire(fixes, validation)
    candidates["heuristique"] = {c.doc_id: predictions_heuristique[c.doc_id] for c in validation}
    temps_par_methode = {"zones_fixes": temps_fixes, "heuristique": float(np.mean(temps_heuristique))}
    if not arguments.sans_yolo:
        for graine in p["graines_yolo"]:
            debut = time.perf_counter()
            poids = entrainer_yolo(config, couvertures, graine)
            duree = time.perf_counter() - debut
            fichier_trace = DOSSIER / f"entrainement_yolo_graine_{graine}.json"
            if fichier_trace.exists():
                duree = float(lire_json(fichier_trace)["duree_s"])
            detecteur = DetecteurYOLO(poids, p["taille_image_yolo"])
            nom = f"yolov8n_graine_{graine}"
            candidates[nom], temps_par_methode[nom] = predire(detecteur, validation)
            resultats.setdefault("entrainement_yolo_s", {})[nom] = round(duree, 1)
    for nom, preds in candidates.items():
        valeur, par_classe = map_50(validation, preds)
        resultats["methodes"][nom] = {
            "map50": valeur,
            "ic95_bootstrap": bootstrap_map(validation, preds),
            "ap50_par_classe": par_classe,
            "temps_cpu_s_par_page": temps_par_methode[nom],
        }
        ecrire_json(DOSSIER / f"predictions_validation_{nom}.json", preds)
    noms_yolo = [n for n in candidates if n.startswith("yolov8n")]
    if noms_yolo:
        resultats["methodes"]["yolov8n_3_graines"] = resumer([resultats["methodes"][n]["map50"] for n in noms_yolo]).__dict__
    resultats["comparaisons"]["heuristique_moins_zones_fixes"] = bootstrap_difference(
        validation, candidates["heuristique"], candidates["zones_fixes"]
    )
    for nom in noms_yolo:
        resultats["comparaisons"][f"{nom}_moins_heuristique"] = bootstrap_difference(validation, candidates[nom], candidates["heuristique"])
    resultats["decision"] = decider(resultats)
    ecrire_json(DOSSIER / "comparaison_detecteurs.json", resultats)
    journal.info("mAP@0,5 : %s", {k: round(v.get("map50", v.get("moyenne", 0)), 3) for k, v in resultats["methodes"].items()})


def decider(resultats: dict[str, Any]) -> dict[str, Any]:
    """Règle 6 : zones fixes, puis heuristique, puis YOLOv8n (au moins 2 graines sur 3)."""
    comparaisons = resultats["comparaisons"]
    retenu = "zones_fixes"
    if comparaisons["heuristique_moins_zones_fixes"]["ic_bas"] > 0:
        retenu = "heuristique"
    graines_gagnantes = [
        nom.removesuffix("_moins_heuristique") for nom, c in comparaisons.items() if nom.startswith("yolov8n") and c["ic_bas"] > 0
    ]
    yolo = sorted((n for n in resultats["methodes"] if n.startswith("yolov8n_graine_")), key=lambda n: resultats["methodes"][n]["map50"])
    graine_mediane = yolo[len(yolo) // 2] if yolo else None
    if retenu == "heuristique" and len(graines_gagnantes) >= 2:
        retenu = "yolov8n"
    return {
        "retenu": retenu,
        "yolo_graines_significatives": graines_gagnantes,
        "yolo_graine_mediane": graine_mediane,
        "atteint_objectif_o2": resultats["methodes"].get(retenu if retenu != "yolov8n" else str(graine_mediane), {}).get("map50", 0.0)
        >= 0.40,
    }


def lire_resultats() -> dict[str, Any]:
    return dict(lire_json(DOSSIER / "comparaison_detecteurs.json"))


if __name__ == "__main__":
    main()
