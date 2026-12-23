"""Extraction structurée d'un mémoire : quatre champs de couverture et résumé.

PDF numérique : texte natif lu dans chaque zone détectée. PDF scanné : OCR
de la zone recadrée sur la page rendue à dpi_ocr, après le prétraitement
retenu. Le résumé est copié depuis la section « Résumé » si elle existe ;
sinon il reste vide. Un champ non établi reste vide.
"""

from __future__ import annotations

import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pdfplumber

from commun.orientation import tourner
from commun.pretraitement_image import VARIANTES
from sous_axe_1_1_corpus.scan import rendre_page, rendre_pages
from sous_axe_1_3_detection.format_yolo.regles_boites import nom_canonique
from sous_axe_1_4_extraction import normalisation_couverture, normalisation_reelle
from sous_axe_1_4_extraction.normalisation import (
    normaliser_annee,
    normaliser_personnes,
    normaliser_resume,
    normaliser_theme,
)
from sous_axe_1_4_extraction.ocr import LigneOCR, MoteurOCR
from sous_axe_1_4_extraction.qualite_crops import couper_en_colonnes, qualite, texte_sombre
from sous_axe_1_4_extraction.resume_reel import chercher_resume, titre_en_tete

try:
    import resource
except ImportError:  # Windows : seul le temps CPU du processus Python est mesuré
    resource = None  # type: ignore[assignment]

CHAMP_PAR_ZONE = {"THEME": "theme", "AUTEURS": "auteurs", "ENCADRANTS": "encadrants", "ANNEE": "annee"}
BANDE_TITRE = 0.15
# Vrais mémoires : un en-tête ou un logo peut précéder le titre du résumé.
BANDE_TITRE_REELLE = 0.3
CARACTERES_PAGE_NATIVE = 200
# « figees » : règles de v0.5.0 et v1.0.0 ; « reelles » : vraies couvertures (v1.1.0, normalisation_reelle) ;
# « couvertures » : lecture par colonnes de v1.2.0 (normalisation_couverture).
REGLES = ("figees", "reelles", "couvertures")
SEPARATEUR_COLONNES = "\f"
# Deux mots d'une même ligne séparés de plus de 30 points appartiennent à deux colonnes (même seuil que la détection).
ECART_COLONNES_PT = 30


@dataclass(frozen=True)
class ParametresExtraction:
    dpi_rendu: int
    dpi_ocr: int
    marge_crop: float
    variante_pretraitement: str
    # Borne de calcul, pas un réglage : le corpus synthétique compte au plus 5 pages.
    pages_max_resume: int = 10
    regles: str = "figees"
    # Vrai pour v1.2.0 : résumé cherché avec les règles des vrais mémoires (resume_reel, D25).
    resume_etendu: bool = False


def temps_cpu() -> float:
    """Temps CPU du processus et de ses enfants terminés (Tesseract tourne en sous-processus)."""
    if resource is None:
        return time.process_time()
    enfants = resource.getrusage(resource.RUSAGE_CHILDREN)
    return time.process_time() + enfants.ru_utime + enfants.ru_stime


def _cle(texte: str) -> str:
    texte = unicodedata.normalize("NFKD", texte.lower())
    return "".join(c for c in texte if not unicodedata.combining(c) and c.isalnum())


def _est_titre_resume(ligne: str) -> bool:
    return _cle(ligne) == "resume"


def _est_fin_resume(ligne: str) -> bool:
    cle = _cle(ligne)
    return cle.startswith("motscles") or cle.startswith("abstract") or cle.startswith("keywords")


def paragraphe_resume(lignes: list[str]) -> list[str] | None:
    """Lignes situées entre le titre « Résumé » et « Mots-clés » (ou la fin de page) ; None si pas de titre."""
    for i, ligne in enumerate(lignes):
        if _est_titre_resume(ligne):
            corps = []
            for suivante in lignes[i + 1 :]:
                if _est_fin_resume(suivante):
                    break
                if suivante.strip():
                    corps.append(suivante)
            return corps
    return None


def _valeur(champ: str, brut: str, regles: str = "figees") -> str | list[str]:
    if regles == "couvertures":
        if champ == "theme":
            return normalisation_couverture.theme(brut)
        if champ in ("auteurs", "encadrants"):
            colonnes = [c.splitlines() for c in brut.split(SEPARATEUR_COLONNES)]
            return normalisation_couverture.personnes_par_colonnes(colonnes, champ == "encadrants")
        return normaliser_annee(brut)
    if regles == "reelles":
        if champ == "theme":
            return normalisation_reelle.normaliser_theme(brut)
        if champ in ("auteurs", "encadrants"):
            return normalisation_reelle.normaliser_personnes(brut)
        return normaliser_annee(brut)
    if champ == "theme":
        return normaliser_theme(brut)
    if champ in ("auteurs", "encadrants"):
        return normaliser_personnes(brut)
    return normaliser_annee(brut)


def _champs_vides() -> dict[str, dict[str, Any]]:
    return {
        "theme": {"valeur": "", "brut": "", "confiance": None},
        "auteurs": {"valeur": [], "brut": "", "confiance": None},
        "encadrants": {"valeur": [], "brut": "", "confiance": None},
        "annee": {"valeur": "", "brut": "", "confiance": None},
        "resume": {"valeur": "", "brut": "", "confiance": None},
    }


def colonnes_ocr(lignes: list[LigneOCR]) -> str:
    """Lignes d'OCR regroupées par colonne (recouvrement horizontal) ; colonnes séparées par un saut de page."""
    colonnes: list[list[LigneOCR]] = []
    for ligne in sorted(lignes, key=lambda x: x.boite[1]):
        for colonne in colonnes:
            commun = min(ligne.boite[2], max(x.boite[2] for x in colonne)) - max(ligne.boite[0], min(x.boite[0] for x in colonne))
            if commun > 0.3 * min(ligne.boite[2] - ligne.boite[0], max(x.boite[2] - x.boite[0] for x in colonne)):
                colonne.append(ligne)
                break
        else:
            colonnes.append([ligne])
    colonnes.sort(key=lambda c: min(x.boite[0] for x in c))
    return SEPARATEUR_COLONNES.join("\n".join(x.texte for x in c) for c in colonnes)


def texte_par_colonnes(zone: Any, separateur: str = "\n") -> str:
    """Texte d'une zone de PDF lue colonne par colonne : deux encadrants côte à côte donnent deux lignes, pas une."""
    lignes: list[list[dict[str, Any]]] = []
    for mot in sorted(zone.extract_words(), key=lambda m: (round(m["top"]), m["x0"])):
        if lignes and abs(mot["top"] - lignes[-1][0]["top"]) < 3:
            lignes[-1].append(mot)
        else:
            lignes.append([mot])
    segments: list[list[dict[str, Any]]] = []
    for ligne in lignes:
        ligne.sort(key=lambda m: m["x0"])
        segments.append([ligne[0]])
        for mot in ligne[1:]:
            if mot["x0"] - segments[-1][-1]["x1"] > ECART_COLONNES_PT:
                segments.append([mot])
            else:
                segments[-1].append(mot)
    colonnes: list[list[list[dict[str, Any]]]] = []
    for segment in segments:
        debut, fin = segment[0]["x0"], segment[-1]["x1"]
        for colonne in colonnes:
            if min(fin, max(s[-1]["x1"] for s in colonne)) > max(debut, min(s[0]["x0"] for s in colonne)):
                colonne.append(segment)
                break
        else:
            colonnes.append([segment])
    colonnes.sort(key=lambda c: min(s[0]["x0"] for s in c))
    return separateur.join("\n".join(" ".join(m["text"] for m in s) for s in c) for c in colonnes)


def _champ_resume(pages: list[list[str]], confiances: list[float]) -> dict[str, Any] | None:
    trouve = chercher_resume(pages)
    if trouve is None:
        return None
    rang, corps = trouve
    return {"valeur": normaliser_resume(corps), "brut": "\n".join(corps), "confiance": confiances[rang]}


def resume_scan(
    chemin_pdf: Path, moteur: MoteurOCR, p: ParametresExtraction, pretraiter: Callable[[np.ndarray], np.ndarray], rotations: list[int]
) -> dict[str, Any] | None:
    """Résumé d'un scan (v1.2.0). Le haut de chaque page est lu d'abord ; seules la page titrée et la suivante sont lues
    en entier. Une page intérieure qui porte du texte natif est lue sans OCR. Arrêt au premier résumé français trouvé."""
    with pdfplumber.open(chemin_pdf) as pdf:
        natives = [(page.extract_text() or "").splitlines() for page in pdf.pages[: p.pages_max_resume]]
    pages: list[list[str]] = [[] for _ in natives]
    confiances = [1.0] * len(natives)

    def lire(i: int) -> None:
        if pages[i]:
            return
        if sum(map(len, natives[i])) >= CARACTERES_PAGE_NATIVE:
            pages[i] = natives[i]
            return
        resultat = moteur.reconnaitre(pretraiter(rendre(i)))
        pages[i], confiances[i] = [ligne.texte for ligne in resultat.lignes], resultat.confiance_moyenne

    def rendre(i: int) -> np.ndarray:
        image = rendre_page(chemin_pdf, p.dpi_ocr, i)
        return np.asarray(tourner(image, rotations[i]) if i < len(rotations) and rotations[i] else image)

    def titre_de(i: int) -> str | None:
        if sum(map(len, natives[i])) >= CARACTERES_PAGE_NATIVE:
            haut = natives[i]
        else:
            page = rendre(i)
            haut = [x.texte for x in moteur.reconnaitre(pretraiter(page[: int(BANDE_TITRE_REELLE * page.shape[0])])).lignes]
        trouve = titre_en_tete([x for x in haut if x.strip()])
        return trouve[1] if trouve else None

    secours: dict[str, Any] | None = None
    for i in range(1, len(natives)):
        titre = titre_de(i)
        if titre is None:
            continue
        lire(i)
        if i + 1 < len(natives):
            lire(i + 1)
        champ = _champ_resume(pages, confiances)
        if champ and titre == "resume":
            return champ
        secours = secours or champ
    return secours


def extraire_natif(chemin_pdf: Path, zones: list[dict[str, Any]], p: ParametresExtraction) -> dict[str, dict[str, Any]]:
    champs = _champs_vides()
    echelle = 72 / p.dpi_rendu
    with pdfplumber.open(chemin_pdf) as pdf:
        couverture = pdf.pages[0]
        marge = p.marge_crop * float(couverture.height)
        for zone in zones:
            champ = CHAMP_PAR_ZONE.get(nom_canonique(str(zone["classe"])).upper())
            if champ is None:
                continue  # classe hors contrat : zone ignorée
            boite = (
                max(0.0, zone["x0"] * echelle - marge),
                max(0.0, zone["y0"] * echelle - marge),
                min(float(couverture.width), zone["x1"] * echelle + marge),
                min(float(couverture.height), zone["y1"] * echelle + marge),
            )
            zone_lue = couverture.within_bbox(boite)
            if p.regles != "figees" and champ in ("auteurs", "encadrants"):
                brut = texte_par_colonnes(zone_lue, SEPARATEUR_COLONNES if p.regles == "couvertures" else "\n")
            else:
                brut = zone_lue.extract_text() or ""
            champs[champ] = {"valeur": _valeur(champ, brut, p.regles), "brut": brut, "confiance": 1.0}
        if p.resume_etendu:
            pages = [(page.extract_text() or "").splitlines() for page in pdf.pages[: p.pages_max_resume]]
            champs["resume"] = _champ_resume(pages, [1.0] * len(pages)) or champs["resume"]
            return champs
        for page in pdf.pages[1 : p.pages_max_resume]:
            lignes = (page.extract_text() or "").splitlines()
            corps = paragraphe_resume(lignes)
            if corps is not None:
                champs["resume"] = {"valeur": normaliser_resume(corps), "brut": "\n".join(corps), "confiance": 1.0}
                break
    return champs


def lire_zone(
    crop: np.ndarray, personnes: bool, moteur: MoteurOCR, pretraiter: Callable[[np.ndarray], np.ndarray], gouttiere_min: float
) -> tuple[str, float]:
    """Texte et confiance d'une zone (v1.2.0).

    Un encadré gris assombrit la moitié d'une zone sans que son texte soit clair : quand le fond paraît sombre, la zone
    est lue telle quelle et inversée, et la lecture la plus sûre est gardée. Les personnes sont lues colonne par colonne."""
    lectures = [crop] if texte_sombre(crop) is crop else [crop, texte_sombre(crop)]
    essais = []
    for image in lectures:
        propre = pretraiter(image)
        resultats = [moteur.reconnaitre(colonne) for colonne in (couper_en_colonnes(propre, gouttiere_min) if personnes else [propre])]
        lignes = [ligne for resultat in resultats for ligne in resultat.lignes]
        confiance = float(np.mean([x.confiance for x in lignes])) if lignes else 0.0
        texte = SEPARATEUR_COLONNES.join(colonnes_ocr(r.lignes) for r in resultats) if personnes else resultats[0].texte
        essais.append((texte, confiance))
    return max(essais, key=lambda essai: essai[1])


def extraire_ocr(
    chemin_pdf: Path, zones: list[dict[str, Any]], moteur: MoteurOCR, p: ParametresExtraction, rotations: list[int] | None = None
) -> dict[str, dict[str, Any]]:
    """``rotations`` : rotation horaire déjà appliquée à chaque page lue par le pipeline (règle 10), reportée ici
    pour que les boîtes, exprimées sur la page remise à l'endroit, tombent sur le bon texte."""
    champs = _champs_vides()
    pretraiter = VARIANTES[p.variante_pretraitement]
    rotations = rotations or []
    pages = [
        np.asarray(tourner(image, rotations[i]) if i < len(rotations) and rotations[i] else image)
        for i, image in enumerate(rendre_pages(chemin_pdf, p.dpi_ocr, 1 if p.resume_etendu else p.pages_max_resume))
    ]
    couverture = pages[0]
    hauteur, largeur = couverture.shape
    echelle = p.dpi_ocr / p.dpi_rendu
    marge = p.marge_crop * hauteur
    for zone in zones:
        champ = CHAMP_PAR_ZONE.get(nom_canonique(str(zone["classe"])).upper())
        if champ is None:
            continue  # classe hors contrat : zone ignorée
        y0 = int(max(0, zone["y0"] * echelle - marge))
        y1 = int(min(hauteur, zone["y1"] * echelle + marge))
        x0 = int(max(0, zone["x0"] * echelle - marge))
        x1 = int(min(largeur, zone["x1"] * echelle + marge))
        if x1 - x0 < 5 or y1 - y0 < 5:
            continue
        crop = np.ascontiguousarray(couverture[y0:y1, x0:x1])
        if p.regles != "figees" and qualite(crop).statut in ("trop_petit", "quasi_vide"):
            champs[champ] = {**champs[champ], "confiance": 0.0}  # rien à lire : le champ part en vérification
            continue
        if p.regles == "couvertures":
            brut, confiance = lire_zone(crop, champ in ("auteurs", "encadrants"), moteur, pretraiter, ECART_COLONNES_PT * p.dpi_ocr / 72)
        else:
            resultat = moteur.reconnaitre(pretraiter(texte_sombre(crop) if p.regles == "reelles" else crop))
            brut, confiance = resultat.texte, resultat.confiance_moyenne
        champs[champ] = {"valeur": _valeur(champ, brut, p.regles), "brut": brut, "confiance": confiance}
    if p.resume_etendu:
        champs["resume"] = resume_scan(chemin_pdf, moteur, p, pretraiter, rotations) or champs["resume"]
        return champs
    for page in pages[1:]:
        bande = page[: int(BANDE_TITRE * page.shape[0])]
        if not any(_est_titre_resume(ligne.texte) for ligne in moteur.reconnaitre(pretraiter(bande)).lignes):
            continue
        resultat = moteur.reconnaitre(pretraiter(page))
        corps = paragraphe_resume([ligne.texte for ligne in resultat.lignes])
        if corps is not None:
            champs["resume"] = {"valeur": normaliser_resume(corps), "brut": "\n".join(corps), "confiance": resultat.confiance_moyenne}
            break
    return champs


def extraire_document(
    document: dict[str, Any],
    racine: Path,
    zones: list[dict[str, Any]],
    moteur: MoteurOCR,
    p: ParametresExtraction,
    rotations: list[int] | None = None,
) -> dict[str, Any]:
    """Entrée extraction.json d'un document ; mesure le temps CPU et le temps écoulé."""
    debut_cpu, debut = temps_cpu(), time.perf_counter()
    chemin = racine / document["fichier"]
    if document["type_pdf"] == "numerique":
        champs, source = extraire_natif(chemin, zones, p), "natif"
    else:
        champs, source = extraire_ocr(chemin, zones, moteur, p, rotations), f"ocr_{moteur.nom}"
    return {
        "doc_id": document["doc_id"],
        "source": source,
        "nb_pages": document["nb_pages"],
        "temps_cpu_s": round(temps_cpu() - debut_cpu, 3),
        "temps_ecoule_s": round(time.perf_counter() - debut, 3),
        "champs": champs,
    }
