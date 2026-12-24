"""Détecteurs des quatre zones derrière une interface commune.

- ``ZonesFixes`` : boîte médiane de chaque classe sur l'entraînement (repli minimal) ;
- ``HeuristiqueMiseEnPage`` : règles sur les lignes de texte positionnées
  (couche texte du PDF ou OCR Tesseract), sans apprentissage ; licence du code
  et de ses dépendances permissive ;
- ``DetecteurYOLO`` : YOLOv8n d'Ultralytics (AGPL-3.0), affiné depuis les poids COCO.

Toutes les boîtes sont en pixels de l'image de page rendue au dpi_rendu.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Protocol

import numpy as np
import pdfplumber
from PIL import Image

from commun.contrats import CLASSES_ZONES
from commun.pretraitement_image import normaliser_fond
from sous_axe_1_3_detection.donnees_detection import Couverture

RE_ENTETE = re.compile(r"universite|faculte|departement")
RE_MENTION = re.compile(r"memoire|travail presente|master|rapport|projet|support de cours")
RE_AUTEURS = re.compile(r"^(presente par|par|redige par|auteurs?|realise par)\b")
RE_ENCADRANTS = re.compile(r"sous la direction|encadr|directeur|directrice|superviseur")
RE_ANNEE = re.compile(r"(19|20)[0-9]{2}")


class Detecteur(Protocol):
    nom: str

    def ajuster(self, couvertures: list[Couverture]) -> None: ...

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]: ...


def _boite(classe: str, b: list[float], confiance: float) -> dict[str, Any]:
    return {"classe": classe, "x0": float(b[0]), "y0": float(b[1]), "x1": float(b[2]), "y1": float(b[3]), "confiance": confiance}


class ZonesFixes:
    nom = "zones_fixes"

    def __init__(self) -> None:
        self.medianes: dict[str, np.ndarray] = {}

    def ajuster(self, couvertures: list[Couverture]) -> None:
        for classe in CLASSES_ZONES:
            relatives = [
                [b["x0"] / c.largeur, b["y0"] / c.hauteur, b["x1"] / c.largeur, b["y1"] / c.hauteur]
                for c in couvertures
                for b in c.boites
                if b["classe"] == classe
            ]
            self.medianes[classe] = np.median(np.array(relatives), axis=0)

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
        echelle = np.array([couverture.largeur, couverture.hauteur] * 2)
        return [_boite(c, list(m * echelle), 0.5) for c, m in self.medianes.items()]


@dataclass
class Ligne:
    texte: str
    boite: list[float]

    @property
    def cle(self) -> str:
        texte = unicodedata.normalize("NFKD", self.texte.lower())
        return "".join(c for c in texte if not unicodedata.combining(c)).strip()

    @property
    def hauteur(self) -> float:
        return self.boite[3] - self.boite[1]

    @property
    def centre_x(self) -> float:
        return (self.boite[0] + self.boite[2]) / 2


def lignes_natives(chemin_pdf: Path, echelle: float) -> list[Ligne]:
    """Lignes de la page 1 reconstituées à partir des mots pdfplumber.

    Tolérance verticale de 3 points ; une ligne est coupée quand deux mots
    successifs sont séparés de plus de 30 points, ce qui sépare deux colonnes.
    """
    with pdfplumber.open(chemin_pdf) as pdf:
        mots = pdf.pages[0].extract_words(keep_blank_chars=False, use_text_flow=False)
    mots.sort(key=lambda m: (round(m["top"]), m["x0"]))
    groupes: list[list[dict[str, Any]]] = []
    for mot in mots:
        if groupes and abs(mot["top"] - groupes[-1][0]["top"]) < 3:
            groupes[-1].append(mot)
        else:
            groupes.append([mot])
    segments: list[list[dict[str, Any]]] = []
    for groupe in groupes:
        groupe.sort(key=lambda m: m["x0"])
        segments.append([groupe[0]])
        for mot in groupe[1:]:
            if mot["x0"] - segments[-1][-1]["x1"] > 30:
                segments.append([mot])
            else:
                segments[-1].append(mot)
    lignes = []
    for groupe in segments:
        boite = [
            min(m["x0"] for m in groupe),
            min(m["top"] for m in groupe),
            max(m["x1"] for m in groupe),
            max(m["bottom"] for m in groupe),
        ]
        lignes.append(Ligne(" ".join(m["text"] for m in groupe), [v * echelle for v in boite]))
    return lignes


def lignes_ocr(chemin_image: Path) -> list[Ligne]:
    from sous_axe_1_4_extraction.ocr import MoteurTesseract

    gris = normaliser_fond(np.asarray(Image.open(chemin_image).convert("L")))
    resultat = MoteurTesseract("fra", psm=3).reconnaitre(gris)
    return [Ligne(ligne.texte, ligne.boite) for ligne in resultat.lignes]


def _union(lignes: list[Ligne], marge: float) -> list[float]:
    return [
        min(ligne.boite[0] for ligne in lignes) - marge,
        min(ligne.boite[1] for ligne in lignes) - marge,
        max(ligne.boite[2] for ligne in lignes) + marge,
        max(ligne.boite[3] for ligne in lignes) + marge,
    ]


def _valeurs_sous(libelle: Ligne, lignes: list[Ligne], largeur: float, arrets: set[int]) -> list[Ligne]:
    """Lignes de valeur sous un libellé, dans la même colonne, jusqu'au premier grand écart vertical."""
    valeurs: list[Ligne] = []
    bas = libelle.boite[3]
    for i, ligne in enumerate(lignes):
        if ligne.boite[1] <= libelle.boite[1] + 1:
            continue
        meme_colonne = (
            abs(ligne.centre_x - libelle.centre_x) < 0.12 * largeur
            or abs(ligne.boite[0] - libelle.boite[0]) < 0.03 * largeur
            or abs(ligne.boite[2] - libelle.boite[2]) < 0.03 * largeur
        )
        if not meme_colonne:
            continue
        if i in arrets or ligne.cle.endswith(":"):
            break
        if ligne.boite[1] - bas > 2.2 * max(ligne.hauteur, 1.0):
            break
        valeurs.append(ligne)
        bas = ligne.boite[3]
    return valeurs


def zones_par_regles(lignes: list[Ligne], largeur: float, hauteur: float, marge: float) -> list[dict[str, Any]]:
    lignes = sorted(lignes, key=lambda ligne: (ligne.boite[1], ligne.boite[0]))
    index_auteurs = next((i for i, ligne in enumerate(lignes) if RE_AUTEURS.search(ligne.cle)), None)
    index_encadrants = next((i for i, ligne in enumerate(lignes) if RE_ENCADRANTS.search(ligne.cle)), None)
    libelles = {i for i in (index_auteurs, index_encadrants) if i is not None}
    index_annee = None
    for i, ligne in enumerate(lignes):
        if RE_ANNEE.search(ligne.cle) and ligne.boite[1] > 0.5 * hauteur and i not in libelles:
            index_annee = i
    arrets = libelles | ({index_annee} if index_annee is not None else set())
    zones = []
    if index_auteurs is not None and (valeurs := _valeurs_sous(lignes[index_auteurs], lignes, largeur, arrets)):
        zones.append(_boite("AUTEURS", _union(valeurs, marge), 1.0))
    if index_encadrants is not None and (valeurs := _valeurs_sous(lignes[index_encadrants], lignes, largeur, arrets)):
        zones.append(_boite("ENCADRANTS", _union(valeurs, marge), 1.0))
    if index_annee is not None:
        zones.append(_boite("ANNEE", _union([lignes[index_annee]], marge), 1.0))
    premier_libelle = min(libelles) if libelles else len(lignes)
    candidates = [
        i
        for i in range(premier_libelle)
        if not RE_ENTETE.search(lignes[i].cle) and not RE_MENTION.search(lignes[i].cle) and len(lignes[i].cle) > 3
    ]
    if candidates:
        # Le titre est la suite contiguë de lignes de plus grande hauteur moyenne.
        suites: list[list[int]] = []
        for i in candidates:
            if suites and i == suites[-1][-1] + 1:
                suites[-1].append(i)
            else:
                suites.append([i])
        meilleure = max(suites, key=lambda s: float(np.mean([lignes[i].hauteur for i in s])))
        zones.append(_boite("THEME", _union([lignes[i] for i in meilleure], marge), 1.0))
    return zones


class HeuristiqueMiseEnPage:
    nom = "heuristique"

    def __init__(self, dpi_rendu: int = 150) -> None:
        self.echelle = dpi_rendu / 72
        self.marge = 2.0 * self.echelle

    def ajuster(self, couvertures: list[Couverture]) -> None:
        """Aucun paramètre appris : les règles sont fixées a priori."""

    def lignes(self, couverture: Couverture) -> list[Ligne]:
        if couverture.type_pdf == "numerique":
            return lignes_natives(couverture.fichier_pdf, self.echelle)
        return lignes_ocr(couverture.image)

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
        return zones_par_regles(self.lignes(couverture), couverture.largeur, couverture.hauteur, self.marge)


class DetecteurYOLO:
    """Enveloppe d'inférence YOLOv8n ; l'entraînement est piloté par entrainer_yolo.py."""

    nom = "yolov8n"

    def __init__(self, poids: Path, taille_image: int, confiance_min: float = 0.001) -> None:
        from ultralytics import YOLO

        self.modele = YOLO(str(poids))
        self.taille_image = taille_image
        self.confiance_min = confiance_min

    def ajuster(self, couvertures: list[Couverture]) -> None:
        """Les poids sont déjà entraînés."""

    def predire(self, couverture: Couverture) -> list[dict[str, Any]]:
        resultats: Any = self.modele.predict(
            str(couverture.image), imgsz=self.taille_image, conf=self.confiance_min, device="cpu", verbose=False
        )
        resultat = resultats[0]
        boites: list[dict[str, Any]] = []
        if resultat.boxes is None:
            return boites
        for xyxy, classe, confiance in zip(
            resultat.boxes.xyxy.tolist(), resultat.boxes.cls.tolist(), resultat.boxes.conf.tolist(), strict=True
        ):
            boites.append(_boite(CLASSES_ZONES[int(classe)], xyxy, float(confiance)))
        return boites


def meilleure_par_classe(boites: list[dict[str, Any]], seuil: float) -> list[dict[str, Any]]:
    """Sortie du pipeline : une boîte par classe, la plus confiante au-dessus du seuil."""
    retenues = []
    for classe in CLASSES_ZONES:
        candidates = [b for b in boites if b["classe"] == classe and b.get("confiance", 1.0) >= seuil]
        if candidates:
            retenues.append(max(candidates, key=lambda b: b.get("confiance", 1.0)))
    return retenues
