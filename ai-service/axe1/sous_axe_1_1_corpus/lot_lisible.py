"""Lot scanné lisible et paramètres du prétraitement minimal.

Classe chaque page scannée du développement selon l'erreur de caractères de
Tesseract mesurée par les deux échantillons de l'expérience de prétraitement
(1.4), complétée pour les autres pages par ``mesure_cer_scans.py`` (même protocole),
et écrit les paramètres du prétraitement retenu. Une page sans mesure d'erreur
reste « non évaluée » : elle n'est pas déclarée lisible faute de preuve.
"""

from __future__ import annotations

import csv
from pathlib import Path

import cv2
import yaml

from commun.config import RACINE_AXE1
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal
from commun.pretraitement_image import SIGMA_FOND
from sous_axe_1_1_corpus.lisibilite import SEUIL_CER_EXPLOITABLE

DOSSIER_11 = RACINE_AXE1 / "resultats" / "1_1_corpus"
DOSSIER_14 = RACINE_AXE1 / "resultats" / "1_4_extraction"
ECHANTILLONS = ("exploration", "confirmation")
FICHIER_COMPLET = "cer_scans_developpement.csv"
CLES_PAGE = ("doc_id", "page")
journal = configurer_journal("lot_lisible")


def statut_page(cer_retenu: float | None, seuil: float) -> str:
    """Exploitable si l'erreur avec le prétraitement retenu est au plus égale au seuil."""
    if cer_retenu is None:
        return "non_evalue"
    return "exploitable" if cer_retenu <= seuil else "non_exploitable"


def lire_cer(chemin: Path, retenue: str) -> dict[tuple[str, int], dict[str, float]]:
    """Erreur de caractères par page, pour « aucun » et pour la variante retenue."""
    resultat: dict[tuple[str, int], dict[str, float]] = {}
    with chemin.open(encoding="utf-8") as flux:
        for ligne in csv.DictReader(flux):
            if ligne["variante"] in ("aucun", retenue):
                cle = (ligne["doc_id"], int(ligne["page"]))
                resultat.setdefault(cle, {})[ligne["variante"]] = float(ligne["cer"])
    return resultat


def construire_lot(dossier_11: Path, dossier_14: Path, seuil: float) -> tuple[list[dict[str, object]], str]:
    retenue = lire_json(dossier_14 / "pretraitement_decision.json")["retenue"]
    mesures: dict[tuple[str, int], tuple[str, dict[str, float]]] = {}
    for echantillon in ECHANTILLONS:
        for cle, valeurs in lire_cer(dossier_14 / f"pretraitement_{echantillon}_par_page.csv", retenue).items():
            if cle in mesures:
                raise ValueError(f"page mesurée dans deux échantillons : {cle}")
            mesures[cle] = (echantillon, valeurs)
    # Mesure complète (mesure_cer_scans.py) : seulement pour les pages hors échantillons,
    # pour ne jamais remplacer une mesure de l'expérience de prétraitement.
    complet = dossier_11 / FICHIER_COMPLET
    if complet.exists():
        for cle, valeurs in lire_cer(complet, retenue).items():
            mesures.setdefault(cle, ("complet", valeurs))
    lignes: list[dict[str, object]] = []
    with (dossier_11 / "lisibilite_scans.csv").open(encoding="utf-8") as flux:
        for ligne in csv.DictReader(flux):
            cle = (ligne["doc_id"], int(ligne["page"]))
            echantillon, valeurs = mesures.get(cle, ("", {}))
            cer_retenu = valeurs.get(retenue)
            lignes.append(
                {
                    "doc_id": cle[0],
                    "page": cle[1],
                    "nettete": ligne["nettete"],
                    "contraste": ligne["contraste"],
                    "inclinaison_estimee": ligne["inclinaison_estimee"],
                    "echantillon": echantillon,
                    "cer_sans_pretraitement": valeurs.get("aucun", ""),
                    "cer_retenu": "" if cer_retenu is None else cer_retenu,
                    "statut": statut_page(cer_retenu, seuil),
                }
            )
    return lignes, retenue


def main() -> None:
    lignes, retenue = construire_lot(DOSSIER_11, DOSSIER_14, SEUIL_CER_EXPLOITABLE)
    with (DOSSIER_11 / "lot_scanne_lisible.csv").open("w", newline="", encoding="utf-8") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=list(lignes[0]))
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    comptes = {s: sum(1 for ligne in lignes if ligne["statut"] == s) for s in ("exploitable", "non_exploitable", "non_evalue")}
    parametres = {
        "pretraitement_retenu": retenue,
        "operation": "division de la page en niveaux de gris par son fond estimé",
        "sigma_flou_gaussien_fond_pixels": SIGMA_FOND,
        "redressement": "non retenu",
        "seuil_erreur_caracteres_exploitable": SEUIL_CER_EXPLOITABLE,
        "pages_scannees_developpement": len(lignes),
        "pages_par_statut": comptes,
        "sources": ["pretraitement_decision.json", "pretraitement_exploration_par_page.csv", "pretraitement_confirmation_par_page.csv"]
        + ([FICHIER_COMPLET] if (DOSSIER_11 / FICHIER_COMPLET).exists() else []),
        "version_opencv": cv2.__version__,
    }
    with (DOSSIER_11 / "parametres_pretraitement.yaml").open("w", encoding="utf-8") as flux:
        yaml.safe_dump(parametres, flux, allow_unicode=True, sort_keys=False)
    journal.info("lot écrit : %s", comptes)


if __name__ == "__main__":
    main()
