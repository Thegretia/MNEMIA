"""Règles des vraies couvertures (v1.1.0) : libellés, colonnes, année, combinaison avec YOLO. Tous les noms sont inventés."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from sous_axe_1_3_detection.detecteurs import HeuristiqueMiseEnPage, Ligne
from sous_axe_1_3_detection.donnees_detection import Couverture
from sous_axe_1_3_detection.regles_couverture_reelle import DetecteurCombine, HeuristiqueLibelles, meme_endroit, zones_par_libelles
from sous_axe_1_4_extraction import normalisation_reelle as nr

L, H = 1240.0, 1754.0


def _l(texte: str, x0: float, y0: float, x1: float, h: float = 22) -> Ligne:
    return Ligne(texte, [x0, y0, x1, y0 + h])


def _zones(lignes: list[Ligne]) -> dict[str, dict[str, Any]]:
    return {z["classe"]: z for z in zones_par_libelles(lignes, L, H, 0.0)}


COUVERTURE = [
    _l("UNIVERSITE DE TEST", 200, 160, 600),
    _l("MEMOIRE DE FIN D'ETUDES", 300, 520, 940, 40),
    _l("THEME : CONCEPTION D'UNE PLATEFORME DE", 170, 850, 1075, 28),
    _l("SUIVI : CAS DE LA SOCIETE EXEMPLE", 200, 895, 1047, 28),
    _l("Effectué du 03 Février au 04 Juillet 2025 à Exemple", 250, 1029, 995),
    _l("Par", 608, 1077, 638),
    _l("EXEMPLE ALPHA BETA", 446, 1124, 798),
    _l("Encadrant professionnel :", 766, 1196, 1039),
    _l("Encadrants académiques :", 159, 1198, 437),
    _l("M. GAMMA Delta", 767, 1246, 994),
    _l("Pr. EPSILON Zeta", 158, 1248, 379),
    _l("Responsable logiciel", 768, 1274, 937),
    _l("Maître de conférences", 156, 1278, 368),
    _l("Dr. ETA Theta", 156, 1335, 408),
    _l("Chargé de cours", 154, 1370, 318),
    _l("Année académique : 2024", 457, 1452, 716),
]


def test_couverture_a_deux_colonnes() -> None:
    zones = _zones(COUVERTURE)
    assert {c: z["ancrage"] for c, z in zones.items()} == dict.fromkeys(("AUTEURS", "ENCADRANTS", "ANNEE", "THEME"), "libelle")
    assert (zones["THEME"]["y0"], zones["THEME"]["y1"]) == (850, 923)
    assert (zones["AUTEURS"]["y0"], zones["AUTEURS"]["y1"]) == (1124, 1146)
    e = zones["ENCADRANTS"]
    assert (e["x0"], e["y0"], e["x1"], e["y1"]) == (154, 1246, 994, 1392)
    # L'OCR n'a lu que « 2024 » : la zone s'étend à droite pour que le recadrage contienne « - 2025 ».
    assert zones["ANNEE"]["x1"] > 800


def test_colonnes_auteurs_et_encadrants_face_a_face() -> None:
    zones = _zones(
        [
            _l("Titre du travail", 300, 400, 900, 40),
            _l("Auteur :", 125, 637, 237),
            _l("Encadré par :", 929, 637, 1115),
            _l("EXEMPLE Alpha", 125, 681, 358),
            _l("Dr. GAMMA Delta, Maître de Conférences", 601, 681, 1115),
            _l("2018", 595, 1505, 646),
        ]
    )
    assert zones["AUTEURS"]["x1"] == 358 and zones["ENCADRANTS"]["x0"] == 601
    assert zones["ANNEE"]["ancrage"] == "annee_lue" and zones["THEME"]["ancrage"] == "position"


def test_un_titre_qui_continue_par_par_n_est_pas_un_auteur() -> None:
    lignes = [
        _l("Modélisation de processus", 300, 500, 900, 36),
        _l("par méthodes variationnelles", 300, 545, 900, 36),
        _l("Présenté par : EXEMPLE Alpha", 300, 800, 700),
        _l("Soutenu publiquement en 2019", 473, 1282, 757),
    ]
    zones = _zones(lignes)
    assert zones["THEME"]["y1"] == 581 and zones["AUTEURS"]["y0"] == 800 and 450 < zones["AUTEURS"]["x0"] < 520
    assert zones["ANNEE"]["y0"] == 1282
    assert _zones([_l("Par EXEMPLE ALPHA", 300, 800, 700)])["AUTEURS"]["ancrage"] == "libelle"


def test_date_de_stage_n_est_pas_l_annee() -> None:
    assert "ANNEE" not in _zones([_l("Effectué du 3 mars au 4 juin 2024", 250, 1029, 995)])


class _Faux:
    nom = "faux"

    def __init__(self, boites: list[dict[str, Any]]) -> None:
        self.boites = boites

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
        return self.boites


def _b(classe: str, y0: float, confiance: float = 0.9, ancrage: str | None = None) -> dict[str, Any]:
    boite: dict[str, Any] = {"classe": classe, "x0": 100.0, "y0": y0, "x1": 500.0, "y1": y0 + 40, "confiance": confiance}
    return {**boite, "ancrage": ancrage} if ancrage else boite


def test_combinaison_libelle_puis_yolo_puis_position() -> None:
    regles = [_b("AUTEURS", 100, 1, "libelle"), _b("THEME", 300, 1, "position"), _b("ANNEE", 900, 1, "position")]
    yolo = [_b("AUTEURS", 700), _b("THEME", 600), _b("ANNEE", 905), _b("ENCADRANTS", 800), _b("ENCADRANTS", 20, 0.1)]
    couverture = Couverture("MNM-350001", Path(), 1240, 1754, "scan", Path(), -1, [])
    combine = DetecteurCombine(_Faux(regles), _Faux(yolo))  # type: ignore[arg-type]
    zones = {z["classe"]: (z["y0"], z["ancrage"]) for z in combine.predire(couverture)}
    # Libellé gardé ; thème par position contredit par YOLO : YOLO ; année au même endroit : règle ; manquant : YOLO.
    assert zones == {"AUTEURS": (100, "libelle"), "THEME": (600, "yolo"), "ANNEE": (900, "position"), "ENCADRANTS": (800, "yolo")}
    # Une année lue dans le texte n'est jamais contredite ; un thème ne l'est que par une boîte sûre à 0,5 au moins.
    lue = DetecteurCombine(_Faux([_b("ANNEE", 900, 1, "annee_lue"), regles[1]]), _Faux([_b("ANNEE", 100), _b("THEME", 600, 0.4)]))  # type: ignore[arg-type]
    assert {z["classe"]: z["y0"] for z in lue.predire(couverture)} == {"ANNEE": 900, "THEME": 300}
    seul = DetecteurCombine(_Faux(regles), None)  # type: ignore[arg-type]
    assert seul.predire(couverture) == regles and seul.nom == "faux"
    assert not meme_endroit(_b("THEME", 0), _b("THEME", 500))


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("Pr. EPSILON Zeta\nMaître de conférences\nDr. ETA Theta\nChargé de cours", ["EPSILON Zeta", "ETA Theta"]),
        ("M. GAMMA Delta\nResponsable logiciel", ["GAMMA Delta"]),
        ("NOMS ET PRENOMS : EXEMPLE ALPHA (21G00123)\nMatricule : 21G00123", ["EXEMPLE ALPHA"]),
        ("Rédigé et soutenu par : EXEMPLE Alpha et GAMMA Delta", ["EXEMPLE Alpha", "GAMMA Delta"]),
        ("Dr-Ing. ETA Theta, Chargé de Cours\nDr-Ing. ETA Theta", ["ETA Theta"]),
        ("Pr. Dr. EPSILON", ["EPSILON"]),
        ("Encadrant académique :\nPr EPSILON Zeta", ["EPSILON Zeta"]),
        ("Ingénieur informaticien\nle", []),
        ("Drissa ALPHA\nMarie BETA", ["Drissa ALPHA", "Marie BETA"]),
    ],
)
def test_personnes(brut: str, attendu: list[str]) -> None:
    assert nr.normaliser_personnes(brut) == attendu


@pytest.mark.parametrize(
    ("brut", "attendu"),
    [
        ("THEME : MISE EN PLACE D'UN OUTIL\nDE SUIVI : CAS EXEMPLE", "MISE EN PLACE D'UN OUTIL DE SUIVI : CAS EXEMPLE"),
        ("HEME : MISE EN PLACE", "MISE EN PLACE"),
        ("« Étude d'un sol »", "Étude d'un sol"),
        ("Capteurs optiques : analyse", "Capteurs optiques : analyse"),
        ("Sujet du mémoire : Étude", "Étude"),
    ],
)
def test_theme(brut: str, attendu: str) -> None:
    assert nr.normaliser_theme(brut) == attendu


def test_heuristique_figee_inchangee() -> None:
    """La v1.0.0 garde sa classe et son nom : la recette du test scellé n'est pas touchée."""
    assert HeuristiqueLibelles.nom == "heuristique_libelles" and HeuristiqueMiseEnPage.nom == "heuristique"
