"""Contrôle des transcriptions natives des vrais mémoires : pertes de texte utiles au GRU (J2 de FOUODJI Prudencia).

Entrée : les PDF natifs d'un dossier privé (par défaut ``<prive>/01_PDF_natifs``), 3 premières pages.
Sorties, dans ``<prive>/controle_texte`` (jamais dans le dépôt, ce sont de vrais mémoires) :

- ``mesures_natifs.csv`` : une ligne d'indicateurs par PDF, aucun texte copié ;
- ``echantillon_a_controler.csv`` : 30 PDF tirés avec une graine fixe, colonnes à remplir à la main ;
- ``resume_natifs.json`` : effectifs seulement, seul fichier publiable (``--publier``).

Les alertes suivent les conclusions du rapport du 19 décembre 2026 : un PDF d'une ou deux pages est signalé
(8 des 17 défauts constatés à la main étaient invisibles) et une police n'est dite mal décodée que si les
caractères privés ne sont pas de simples puces de mise en forme (4 fausses alertes sur 4 ouvertes).

Usage : ``python -m donnees_reelles.controle_natifs --prive <dossier privé> [--source <dossier>] [--publier]``.
"""

from __future__ import annotations

import argparse
import csv
import random
import re
import unicodedata
from collections import Counter
from pathlib import Path
from typing import Any

import pymupdf

from commun.config import RACINE_AXE1
from commun.fichiers_json import ecrire_json
from commun.journalisation import configurer_journal

PAGES = 3
PAGES_MIN = 3  # un mémoire de moins de 3 pages est une couverture seule ou un extrait
CARACTERES_MIN = 50
GRAINE = 42
TAILLE_ECHANTILLON = 30
MAX_ALERTES = 10
COUVERTURE_IMAGE = 0.6
# Au-delà de cette part, les caractères privés ne sont plus des puces isolées mais du texte illisible.
PART_PRIVE_MAX = 0.02
# Indices que le GRU utilise, comparés sur du texte sans accents ni majuscules.
INDICES = {
    "soutenu": r"soutenu|soutenance|defended|defense",
    "directeur": r"directeur|encadr|supervis|sous la direction",
    "annee": r"\b(19|20)\d{2}\b",
    "memoire": r"memoire|thesis|these|rapport",
    "diplome": r"ingenieur|master|licence|diplome",
}
ALERTES = ("texte_quasi_absent", "peu_de_pages", "police_mal_decodee", "couverture_en_image", "indices_manquants")
RE_PUCE = re.compile(r"(?m)^\s*[\ue000-\uf8ff\ufffd](?=\s|$)")
RE_CESURE = re.compile(r"(?<=\w)-\n(?=[a-zà-ÿ])")
SORTIE_PUBLIQUE = RACINE_AXE1 / "resultats" / "donnees_reelles" / "controle_natifs.json"
journal = configurer_journal("controle_natifs")


def sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if not unicodedata.combining(c))


def nettoyer(texte: str) -> str:
    """Nettoyage conservateur : ligatures (NFKC), césures recollées, espaces réduits ; aucun mot retiré."""
    texte = unicodedata.normalize("NFKC", texte).replace("\u00ad", "")
    return " ".join(RE_CESURE.sub("", texte).split())


def indicateurs(brut: str, pages: int, pages_vides: int, couverture_image: bool) -> dict[str, Any]:
    """Indicateurs et alertes calculés sur le texte des premières pages ; le texte n'est pas conservé."""
    propre = nettoyer(brut)
    hors_puces = RE_PUCE.sub("", brut)
    illisibles = sum(c == "\ufffd" or 0xE000 <= ord(c) <= 0xF8FF for c in hors_puces)
    motifs_cid = len(re.findall(r"\(cid:\d+\)", brut))
    norme = sans_accents(propre)
    presents = {nom: bool(re.search(motif, norme)) for nom, motif in INDICES.items()}
    alertes = []
    if len(propre) < CARACTERES_MIN:
        alertes.append("texte_quasi_absent")
    if pages < PAGES_MIN:
        alertes.append("peu_de_pages")
    if motifs_cid or illisibles > PART_PRIVE_MAX * max(len(propre), 1):
        alertes.append("police_mal_decodee")
    if couverture_image:
        alertes.append("couverture_en_image")
    if not (presents["annee"] and presents["memoire"]):
        alertes.append("indices_manquants")
    return {
        "pages": pages,
        "pages_sans_texte": pages_vides,
        "caracteres": len(propre),
        "caracteres_illisibles": illisibles,
        "motifs_cid": motifs_cid,
        "ligatures": sum(0xFB00 <= ord(c) <= 0xFB06 for c in brut),
        "cesures": len(RE_CESURE.findall(brut)),
        **{f"indice_{nom}": "oui" if present else "non" for nom, present in presents.items()},
        "alertes": ";".join(alertes),
    }


def analyser(chemin: Path) -> dict[str, Any]:
    """Une ligne d'indicateurs par PDF ; un PDF illisible est signalé sans arrêter le contrôle."""
    try:
        with pymupdf.open(chemin) as document:
            brut, vides, image = "", 0, False
            for i in range(min(PAGES, len(document))):
                page = document[i]
                texte = page.get_text()
                brut += "\n" + texte
                vides += len(texte.strip()) < 20
                if i == 0:
                    aire = page.rect.width * page.rect.height
                    image = any(pymupdf.Rect(b["bbox"]).get_area() > COUVERTURE_IMAGE * aire for b in page.get_image_info())
            return {"doc_id": chemin.stem, "erreur": "", **indicateurs(brut, len(document), vides, image)}
    except Exception as erreur:  # PDF cassé
        return {"doc_id": chemin.stem, "erreur": type(erreur).__name__, "alertes": "texte_quasi_absent"}


def tirer_echantillon(mesures: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Au plus 10 PDF avec alerte, le reste sans alerte ; graine fixe, donc tirage reproductible."""
    avec = [m for m in mesures if m["alertes"]]
    sans = [m for m in mesures if not m["alertes"]]
    tirage = random.Random(GRAINE)
    choix = tirage.sample(avec, min(MAX_ALERTES, len(avec)))
    return choix + tirage.sample(sans, min(TAILLE_ECHANTILLON - len(choix), len(sans)))


def resumer_mesures(mesures: list[dict[str, Any]]) -> dict[str, Any]:
    comptes = Counter(a for m in mesures for a in m["alertes"].split(";") if a)
    n = len(mesures)
    return {
        "pdf_natifs": n,
        "pages_controlees": PAGES,
        "alertes": {a: {"pdf": comptes[a], "part": round(comptes[a] / n, 3) if n else 0.0} for a in ALERTES},
        "pdf_avec_ligatures": sum(1 for m in mesures if m.get("ligatures")),
        "pdf_avec_cesures": sum(1 for m in mesures if m.get("cesures")),
        "pdf_illisibles": sum(1 for m in mesures if m["erreur"]),
        "note": "indicateurs automatiques : une perte n'est confirmée qu'après contrôle visuel",
    }


def controler(source: Path, sortie: Path) -> dict[str, Any]:
    mesures = [analyser(p) for p in sorted(source.glob("*.pdf"))]
    if not mesures:
        raise FileNotFoundError(f"aucun PDF dans {source}")
    sortie.mkdir(parents=True, exist_ok=True)
    colonnes = list(max(mesures, key=lambda m: len(m)))
    with (sortie / "mesures_natifs.csv").open("w", encoding="utf-8-sig", newline="") as flux:
        ecrivain = csv.DictWriter(flux, fieldnames=colonnes, delimiter=";", restval="")
        ecrivain.writeheader()
        ecrivain.writerows(mesures)
    with (sortie / "echantillon_a_controler.csv").open("w", encoding="utf-8-sig", newline="") as flux:
        lignes = csv.writer(flux, delimiter=";")
        lignes.writerow(["doc_id", "alertes", "perte_constatee", "ou", "mots_perdus_utiles_GRU", "commentaire"])
        lignes.writerows([m["doc_id"], m["alertes"], "", "", "", ""] for m in tirer_echantillon(mesures))
    resume = resumer_mesures(mesures)
    ecrire_json(sortie / "resume_natifs.json", resume)
    return resume


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--prive", type=Path, required=True, help="dossier privé des vrais mémoires, hors du dépôt")
    analyseur.add_argument("--source", type=Path, help="dossier des PDF natifs (défaut : <prive>/01_PDF_natifs)")
    analyseur.add_argument("--publier", action="store_true", help="copie les effectifs dans resultats/donnees_reelles")
    arguments = analyseur.parse_args(argv)
    if RACINE_AXE1.parents[1] in arguments.prive.resolve().parents:
        raise SystemExit("refus : le dossier privé ne peut pas être dans le dépôt")
    resume = controler(arguments.source or arguments.prive / "01_PDF_natifs", arguments.prive / "controle_texte")
    if arguments.publier:
        ecrire_json(SORTIE_PUBLIQUE, resume)
    journal.info("%d PDF natifs contrôlés, alertes %s", resume["pdf_natifs"], {a: v["pdf"] for a, v in resume["alertes"].items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
