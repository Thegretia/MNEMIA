"""Mise en page des PDF numériques synthétiques avec ReportLab.

Chaque ligne dessinée est enregistrée avec sa boîte ; les zones THEME,
AUTEURS, ENCADRANTS et ANNEE sont l'union des boîtes des lignes de valeur
(les libellés comme « Sous la direction de » sont exclus, voir le guide
d'annotation). Les coordonnées sont exprimées en points PDF, origine en haut
à gauche.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import getAscentDescent, stringWidth
from reportlab.pdfgen.canvas import Canvas

from sous_axe_1_1_corpus.contenu import ETABLISSEMENT, FACULTE, GRADES, ContenuDocument

LARGEUR, HAUTEUR = A4
MARGE = 60.0
MARGE_ZONE = 2.0
POLICES = [("Helvetica", "Helvetica-Bold"), ("Times-Roman", "Times-Bold")]


@dataclass
class PageRendue:
    lignes: list[str] = field(default_factory=list)


@dataclass
class ResultatRendu:
    pages: list[PageRendue]
    zones: dict[str, list[float]]
    page_resume: int | None
    annee_texte: str


class _Page:
    """Accumulateur de lignes pour une page ; gère la position verticale et les boîtes."""

    def __init__(self, canvas: Canvas, generateur: random.Random) -> None:
        self.canvas = canvas
        self.generateur = generateur
        self.page = PageRendue()

    def ligne(self, texte: str, police: str, taille: float, y_haut: float, alignement: str, x_gauche: float = MARGE) -> list[float]:
        """Dessine une ligne dont le haut est à ``y_haut`` (repère haut-gauche) et renvoie sa boîte."""
        ascendante, descendante = getAscentDescent(police, taille)
        largeur = stringWidth(texte, police, taille)
        if alignement == "centre":
            x = (LARGEUR - largeur) / 2
        elif alignement == "droite":
            x = LARGEUR - MARGE - largeur
        else:
            x = x_gauche
        ligne_de_base = y_haut + ascendante
        self.canvas.setFont(police, taille)
        self.canvas.drawString(x, HAUTEUR - ligne_de_base, texte)
        self.page.lignes.append(texte)
        return [x, y_haut, x + largeur, ligne_de_base - descendante]

    def paragraphe(self, texte: str, police: str, taille: float, y_haut: float, largeur: float, x_gauche: float = MARGE) -> float:
        """Dessine un paragraphe justifié à gauche et renvoie l'ordonnée sous le dernier interligne."""
        for morceau in simpleSplit(texte, police, taille, largeur):
            self.ligne(morceau, police, taille, y_haut, "gauche", x_gauche)
            y_haut += taille * 1.35
        return y_haut


def _union(boites: list[list[float]]) -> list[float]:
    return [
        min(b[0] for b in boites) - MARGE_ZONE,
        min(b[1] for b in boites) - MARGE_ZONE,
        max(b[2] for b in boites) + MARGE_ZONE,
        max(b[3] for b in boites) + MARGE_ZONE,
    ]


def _texte_annee(annee: int, generateur: random.Random) -> str:
    return generateur.choice(
        [
            f"Année académique {annee - 1}-{annee}",
            f"Année académique {annee - 1}/{annee}",
            f"Soutenu publiquement en {annee}",
            f"Juillet {annee}",
            f"{annee}",
        ]
    )


def _ligne_encadrant(nom: str, titre: str, generateur: random.Random) -> str:
    texte = f"{titre} {nom}"
    if generateur.random() < 0.4:
        texte += f", {generateur.choice(GRADES)}"
    return texte


def _logos(canvas: Canvas, generateur: random.Random) -> None:
    """Formes géométriques simples qui tiennent lieu de logos."""
    canvas.setLineWidth(1.2)
    if generateur.random() < 0.7:
        canvas.circle(MARGE + 25, HAUTEUR - 70, 22, stroke=1, fill=0)
    if generateur.random() < 0.7:
        canvas.rect(LARGEUR - MARGE - 50, HAUTEUR - 92, 46, 46, stroke=1, fill=0)


def _couverture(page: _Page, contenu: ContenuDocument, generateur: random.Random) -> tuple[dict[str, list[float]], str]:
    police, police_grasse = generateur.choice(POLICES)
    alignement = generateur.choice(["centre", "centre", "gauche"])
    deux_colonnes = generateur.random() < 0.3 and contenu.encadrants
    canvas = page.canvas
    if generateur.random() < 0.35:
        canvas.setLineWidth(2)
        canvas.rect(30, 30, LARGEUR - 60, HAUTEUR - 60, stroke=1, fill=0)
    _logos(canvas, generateur)
    y = 50.0 + generateur.uniform(0, 20)
    for entete in (ETABLISSEMENT, FACULTE, f"Département de {contenu.domaine}"):
        page.ligne(entete, police_grasse, 11, y, "centre")
        y += 15
    y += generateur.uniform(25, 60)
    page.ligne(contenu.mention_type, police, generateur.choice([11, 12, 13]), y, "centre")
    y += generateur.uniform(40, 70)

    taille_theme = generateur.choice([16, 18, 20, 22])
    boites_theme = []
    for morceau in simpleSplit(contenu.theme, police_grasse, taille_theme, LARGEUR - 2 * MARGE - 20):
        boites_theme.append(page.ligne(morceau, police_grasse, taille_theme, y, alignement))
        y += taille_theme * 1.3
    zones = {"THEME": _union(boites_theme)}
    y += generateur.uniform(40, 80)

    taille_noms = generateur.choice([12, 13, 14])
    libelle_auteurs = generateur.choice(["Présenté par :", "Par :", "Rédigé par :", "Auteur :"])
    libelle_encadrants = generateur.choice(
        ["Sous la direction de :", "Encadrant :", "Directeur de mémoire :", "Encadré par :"]
    )
    lignes_encadrants = [
        _ligne_encadrant(n, t, generateur)
        for n, t in zip(contenu.encadrants, contenu.titres_encadrants, strict=True)
    ]
    if deux_colonnes:
        y_depart = y
        page.ligne(libelle_auteurs, police_grasse, taille_noms, y, "gauche")
        y += taille_noms * 1.5
        boites = []
        for nom in contenu.auteurs:
            boites.append(page.ligne(nom, police, taille_noms, y, "gauche"))
            y += taille_noms * 1.4
        zones["AUTEURS"] = _union(boites)
        y_gauche = y
        y = y_depart
        page.ligne(libelle_encadrants, police_grasse, taille_noms, y, "droite")
        y += taille_noms * 1.5
        boites = []
        for texte in lignes_encadrants:
            boites.append(page.ligne(texte, police, taille_noms, y, "droite"))
            y += taille_noms * 1.4
        zones["ENCADRANTS"] = _union(boites)
        y = max(y, y_gauche)
    else:
        page.ligne(libelle_auteurs, police_grasse, taille_noms, y, alignement)
        y += taille_noms * 1.5
        boites = []
        for nom in contenu.auteurs:
            boites.append(page.ligne(nom, police, taille_noms, y, alignement))
            y += taille_noms * 1.4
        zones["AUTEURS"] = _union(boites)
        if lignes_encadrants:
            y += generateur.uniform(25, 50)
            page.ligne(libelle_encadrants, police_grasse, taille_noms, y, alignement)
            y += taille_noms * 1.5
            boites = []
            for texte in lignes_encadrants:
                boites.append(page.ligne(texte, police, taille_noms, y, alignement))
                y += taille_noms * 1.4
            zones["ENCADRANTS"] = _union(boites)
    texte_annee = _texte_annee(contenu.annee, generateur)
    y_annee = min(max(y + 40, generateur.uniform(HAUTEUR - 260, HAUTEUR - 110)), HAUTEUR - 70)
    zones["ANNEE"] = _union([page.ligne(texte_annee, police, generateur.choice([11, 12, 13]), y_annee, "centre")])
    return zones, texte_annee


def _couverture_article(page: _Page, contenu: ContenuDocument, generateur: random.Random) -> int | None:
    """Première page d'article : titre, auteurs puis résumé sur la même page."""
    police, police_grasse = generateur.choice(POLICES)
    y = 70.0
    page.ligne(contenu.mention_type, police, 10, y, "gauche")
    y += 40
    for morceau in simpleSplit(contenu.theme, police_grasse, 17, LARGEUR - 2 * MARGE):
        page.ligne(morceau, police_grasse, 17, y, "centre")
        y += 22
    y += 15
    page.ligne(", ".join(contenu.auteurs), police, 12, y, "centre")
    y += 18
    page.ligne(f"{ETABLISSEMENT}, {contenu.annee}", police, 10, y, "centre")
    y += 40
    if contenu.a_resume:
        page.ligne("Résumé", police_grasse, 13, y, "gauche")
        y += 22
        y = page.paragraphe(contenu.resume, police, 11, y, LARGEUR - 2 * MARGE)
        y += 15
    page.ligne("1. Introduction", police_grasse, 13, y, "gauche")
    page.paragraphe(contenu.paragraphes_corps[0], police, 11, y + 22, LARGEUR - 2 * MARGE)
    return 1 if contenu.a_resume else None


def construire_pdf_numerique(contenu: ContenuDocument, chemin: Path, nb_pages: int, generateur: random.Random) -> ResultatRendu:
    """Écrit le PDF et renvoie les lignes par page, les zones de couverture et la page du résumé."""
    chemin.parent.mkdir(parents=True, exist_ok=True)
    canvas = Canvas(str(chemin), pagesize=A4, invariant=1)
    canvas.setTitle("Document synthétique MNEMIA")
    canvas.setAuthor("Générateur synthétique MNEMIA")
    canvas.setCreator("mnemia-axe1")
    police, police_grasse = generateur.choice(POLICES)
    pages: list[PageRendue] = []
    zones: dict[str, list[float]] = {}
    texte_annee = str(contenu.annee)
    page_resume: int | None = None

    premiere = _Page(canvas, generateur)
    if contenu.sous_type == "article":
        page_resume = _couverture_article(premiere, contenu, generateur)
    else:
        zones, texte_annee = _couverture(premiere, contenu, generateur)
    pages.append(premiere.page)
    canvas.showPage()

    numero = 2
    if contenu.label == "memoire" and nb_pages >= 3:
        courante = _Page(canvas, generateur)
        titre = generateur.choice(["Dédicace", "Remerciements"])
        courante.ligne(titre, police_grasse, 16, 90, "centre")
        courante.paragraphe(contenu.paragraphes_corps[5], police, 12, 140, LARGEUR - 2 * MARGE)
        pages.append(courante.page)
        canvas.showPage()
        numero += 1
    if contenu.a_resume and contenu.sous_type != "article" and numero <= nb_pages:
        courante = _Page(canvas, generateur)
        courante.ligne("Résumé", police_grasse, 16, 80, "centre")
        y = courante.paragraphe(contenu.resume, police, 12, 120, LARGEUR - 2 * MARGE)
        courante.ligne("Mots-clés : " + contenu.domaine.lower() + ", modélisation, analyse", police, 11, y + 20, "gauche")
        pages.append(courante.page)
        page_resume = numero
        canvas.showPage()
        numero += 1
    indice = 1
    while numero <= nb_pages:
        courante = _Page(canvas, generateur)
        titre = "Introduction générale" if indice == 1 else f"Chapitre {indice - 1}"
        courante.ligne(titre, police_grasse, 15, 80, "gauche")
        y = 115.0
        for paragraphe in contenu.paragraphes_corps[indice % 5 : indice % 5 + 2]:
            y = courante.paragraphe(paragraphe, police, 12, y, LARGEUR - 2 * MARGE) + 12
        pages.append(courante.page)
        canvas.showPage()
        numero += 1
        indice += 1
    canvas.save()
    return ResultatRendu(pages=pages, zones=zones, page_resume=page_resume, annee_texte=texte_annee)
