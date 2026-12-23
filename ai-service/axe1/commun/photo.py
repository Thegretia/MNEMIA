"""Photographie d'une page de garde : redressement et contrôle de qualité (cahier des charges, paragraphes 4.4 et 4.5).

``rectifier`` cherche les quatre coins de la page et la ramène à un A4 droit. Sans quadrilatère sûr, l'image reste telle
quelle et le contrôle le signale. ``controler`` mesure résolution, cadrage, netteté, reflet, exposition et inclinaison ;
chaque critère rend un verdict, et la décision globale est la plus sévère. Les seuils sont dans ``configs/qualite.yaml``.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import yaml
from PIL import Image

from commun.config import RACINE_AXE1
from commun.pretraitement_image import estimer_inclinaison, nettete_laplacien

FICHIER_SEUILS = RACINE_AXE1 / "configs" / "qualite.yaml"
LARGEUR_A4, HAUTEUR_A4 = 2480, 3508
COTE_RECHERCHE = 1000
COTE_MESURE = 1600
TOLERANCE_POLYGONE = 0.02
# Un cadre imprimé sur la couverture est aussi un quadrilatère : la page se reconnaît à son fond, plus clair que la table.
CONTRASTE_FOND_MIN = 25
# Au-delà, la page remplit l'image : l'image vient d'un scanner et n'a pas à être redressée (paragraphe 4.2).
AIRE_PAGE_CADREE = 0.97

ACCEPTE, AVERTISSEMENT, REFUS = "accepte", "avertissement", "refus"
SEVERITE = {ACCEPTE: 0, AVERTISSEMENT: 1, REFUS: 2}
# Tableau 6 du cahier des charges : message affiché et conseil.
MESSAGES = {
    "resolution": (
        "L'image est trop petite pour lire le texte.",
        "Utilisez la résolution maximale de l'appareil et ne zoomez pas avec les doigts.",
    ),
    "cadrage": (
        "La page n'est pas entièrement visible.",
        "Reculez un peu : les quatre coins doivent apparaître, avec une petite marge.",
    ),
    "nettete": (
        "L'image est floue.",
        "Appuyez sur la page pour faire la mise au point, attendez, puis déclenchez sans bouger.",
    ),
    "eblouissement": (
        "Un reflet masque une partie du texte.",
        "Éloignez-vous de la lampe ou de la fenêtre directe et n'utilisez pas le flash.",
    ),
    "exposition": (
        "La photo est trop sombre.",
        "Approchez-vous d'une lumière diffuse, comme une fenêtre sans soleil direct.",
    ),
    "inclinaison": (
        "La page semble très penchée.",
        "Posez la page à plat et tenez le téléphone parallèle à elle.",
    ),
}


@dataclass(frozen=True)
class PageRedressee:
    image: Image.Image
    # Part de l'image couverte par la page ; None quand aucun quadrilatère sûr n'a été trouvé.
    aire: float | None
    redressee: bool


def charger_seuils(fichier: Path = FICHIER_SEUILS) -> dict[str, Any]:
    return dict(yaml.safe_load(fichier.read_text(encoding="utf-8")))


def ordonner_sommets(points: np.ndarray) -> np.ndarray:
    """Haut-gauche, haut-droit, bas-droit, bas-gauche."""
    somme, ecart = points.sum(axis=1), points[:, 1] - points[:, 0]
    return np.array([points[somme.argmin()], points[ecart.argmin()], points[somme.argmax()], points[ecart.argmax()]], dtype=np.float32)


def _page_sur_fond(gris: np.ndarray, sommets: np.ndarray) -> bool:
    """La zone trouvée est plus claire que ce qui l'entoure : c'est une page posée sur une table, pas un cadre imprimé."""
    masque = np.zeros(gris.shape, np.uint8)
    cv2.fillConvexPoly(masque, sommets.astype(np.int32), 255)
    dehors = gris[masque == 0]
    if dehors.size < 0.005 * gris.size:
        return False
    return float(np.median(gris[masque > 0])) - float(np.median(dehors)) >= CONTRASTE_FOND_MIN


def trouver_page(image: np.ndarray, aire_min: float) -> tuple[np.ndarray, float] | None:
    """Quatre coins de la page dans l'image d'origine et part de l'image couverte."""
    k = min(1.0, COTE_RECHERCHE / max(image.shape[:2]))
    petite = cv2.resize(image, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    gris = cv2.GaussianBlur(cv2.cvtColor(petite, cv2.COLOR_RGB2GRAY), (5, 5), 0)
    # Contours francs d'abord ; à défaut, séparation entre papier clair et fond sombre, utile quand un bord est interrompu.
    bords = cv2.morphologyEx(cv2.Canny(gris, 50, 150), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    _, clair = cv2.threshold(gris, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    clair = cv2.morphologyEx(clair, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    for carte in (bords, clair):
        contours, _ = cv2.findContours(carte, cv2.RETR_LIST, cv2.CHAIN_APPROX_SIMPLE)
        for contour in sorted(contours, key=cv2.contourArea, reverse=True)[:5]:
            polygone = cv2.approxPolyDP(contour, TOLERANCE_POLYGONE * cv2.arcLength(contour, True), True)
            aire = cv2.contourArea(polygone) / gris.size
            if len(polygone) == 4 and cv2.isContourConvex(polygone) and aire >= aire_min:
                sommets = ordonner_sommets(polygone.reshape(4, 2).astype(np.float32))
                if _page_sur_fond(gris, sommets):
                    return sommets / k, float(aire)
    return None


def rectifier(image: Image.Image, seuils: dict[str, Any]) -> PageRedressee:
    tableau = np.asarray(image.convert("RGB"))
    trouvee = trouver_page(tableau, float(seuils["cadrage"]["avertissement_min"]))
    if trouvee is None:
        return PageRedressee(image, None, False)
    source, aire = trouvee
    if aire >= AIRE_PAGE_CADREE:
        return PageRedressee(image, aire, False)
    # Une page photographiée en paysage reste en paysage : la rotation est corrigée ensuite, avec le texte (règle 10).
    haut, cote = float(np.linalg.norm(source[1] - source[0])), float(np.linalg.norm(source[3] - source[0]))
    largeur, hauteur = (LARGEUR_A4, HAUTEUR_A4) if haut <= cote else (HAUTEUR_A4, LARGEUR_A4)
    cible = np.array([[0, 0], [largeur, 0], [largeur, hauteur], [0, hauteur]], dtype=np.float32)
    matrice = cv2.getPerspectiveTransform(source.astype(np.float32), cible)
    droite = cv2.warpPerspective(tableau, matrice, (largeur, hauteur), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
    return PageRedressee(Image.fromarray(droite), aire, True)


def _verdict(accepte: bool, refuse: bool) -> str:
    return REFUS if refuse else ACCEPTE if accepte else AVERTISSEMENT


def controler(grand_cote: int, page: PageRedressee, seuils: dict[str, Any]) -> dict[str, Any]:
    """Mesures et verdict par critère, décision globale et motifs prêts à afficher.

    ``grand_cote`` : plus grand côté de l'image d'origine, avant redressement."""
    gris = np.asarray(page.image.convert("L"))
    k = COTE_MESURE / max(gris.shape)
    gris = cv2.resize(gris, None, fx=k, fy=k, interpolation=cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC)
    papier_blanc = float(np.median(gris)) >= seuils["papier_blanc_min"]
    nettete, reflet, exposition = nettete_laplacien(gris), float((gris >= 250).mean()), float(gris.mean())
    angle = abs(estimer_inclinaison(gris))
    s = seuils
    sombre = s["exposition"]
    criteres: dict[str, tuple[float | None, str]] = {
        "resolution": (
            grand_cote,
            _verdict(grand_cote >= s["resolution"]["accepte_min"], grand_cote < s["resolution"]["refus_sous"]),
        ),
        # Sans quadrilatère, la page est traitée telle quelle avec un avertissement (paragraphe 4.4, étape 8).
        "cadrage": (page.aire, _verdict(page.aire is not None and page.aire >= s["cadrage"]["accepte_min"], False)),
        "nettete": (nettete, _verdict(nettete >= s["nettete"]["accepte_min"], nettete < s["nettete"]["refus_sous"])),
        # Jamais un refus : un scan éclairci ou un papier très blanc dépasse le seuil sans aucun reflet (mesure dans le YAML).
        "eblouissement": (reflet, _verdict(not page.redressee or reflet <= s["eblouissement"]["accepte_max"], False)),
        "exposition": (exposition, _verdict(exposition >= sombre["accepte_min"], exposition < sombre["refus_sous"])),
        "inclinaison": (angle, _verdict(angle <= s["inclinaison"]["accepte_max"], angle > s["inclinaison"]["refus_au_dessus"])),
    }
    if papier_blanc and page.aire is None:
        criteres["cadrage"] = (None, ACCEPTE)  # page de scanner enregistrée en image : elle remplit l'image
    decision = max((v for _, v in criteres.values()), key=SEVERITE.__getitem__)
    ordre = sorted((c for c in criteres if criteres[c][1] != ACCEPTE), key=lambda c: -SEVERITE[criteres[c][1]])
    return {
        "decision": decision,
        "mesures": {nom: {"valeur": None if v is None else round(v, 3), "verdict": verdict} for nom, (v, verdict) in criteres.items()},
        "motifs": [{"critere": c, "verdict": criteres[c][1], "message": MESSAGES[c][0], "conseil": MESSAGES[c][1]} for c in ordre],
        "page_redressee": page.redressee,
    }
