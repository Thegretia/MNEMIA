"""Contrôle de l'extraction native et de l'ingestion sur les vrais mémoires (J4 et J5 de MENEHENOUE Cyrielle).

J4 : statut du texte natif de chaque page (``ok``, ``tres_court``, ``corrompu``, ``scan_sans_texte``,
``page_blanche_probable``) et type de chaque document. J5 : ouverture, rendu et dimensions des premières pages.

Entrée : dossiers privés de PDF et d'images. Sorties, dans un dossier privé : ``docs.csv``, ``pages_j4.csv``,
``rendu_j5.csv``, ``echecs.csv`` (sans aucun texte extrait) et ``bilan_chiffre.json`` (effectifs, publiable avec
l'accord du responsable). Une exécution interrompue reprend où elle s'est arrêtée.

Usage : ``python -m donnees_reelles.controle_ingestion --entree <dossier>... --prive <dossier privé> [--echantillon 20]``.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import random
import re
import statistics
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pypdfium2 as pdfium
import pypdfium2.raw as pdfium_c
from PIL import Image

from commun.config import RACINE_AXE1
from commun.corpus import RegistreIdentifiants
from commun.hachage import sha256_fichier
from donnees_reelles.inventaire import FICHIER_REGISTRE

EXT_PDF = {".pdf"}
EXT_IMAGE = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
RE_ANNEE = re.compile(r"\b(19|20)\d{2}\b")
RE_MOTS_CLES = re.compile(
    r"m[ée]moire|soutenu|directeur|encadr|universit|[ée]cole|master|licence|ing[ée]nieur|dipl[oô]me|projet de fin",
    re.IGNORECASE,
)
RE_CID = re.compile(r"\(cid:\d+\)")
PROBLEMES = {"scan_sans_texte", "tres_court", "corrompu"}


@dataclass
class Parametres:
    dossiers_entree: list[str]
    dossier_sortie: str
    exclure_si_chemin_contient: list[str] = field(default_factory=lambda: ["scelle", "scellé", "test_scelle"])
    echantillon_max: int | None = None  # None = tous les documents
    graine: int = 42
    pages_j4_max: int | None = None  # None = toutes les pages
    pages_rendu: int = 3  # J5 : nombre de premieres pages rendues par document
    dpi_rendu: int = 150  # 150 dpi : une page A4 donne 1240 x 1754
    seuil_tres_court: int = 20
    seuil_texte: int = 25
    temps_max_minutes: float | None = None  # arret propre avant la limite de la session Colab


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    m = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (round(max(0.0, c - m), 3), round(min(1.0, c + m), 3))


def centile(valeurs: list[float], q: float) -> float:
    if not valeurs:
        return 0.0
    s = sorted(valeurs)
    return round(s[min(len(s) - 1, int(q * len(s)))], 1)


def lister_fichiers(p: Parametres) -> list[tuple[Path, Path]]:
    """Renvoie (racine, fichier) pour chaque PDF ou image, hors exclusions."""
    trouves = []
    for dossier in p.dossiers_entree:
        racine = Path(dossier)
        for f in sorted(racine.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in EXT_PDF | EXT_IMAGE:
                continue
            chemin = str(f).lower()
            if any(x.lower() in chemin for x in p.exclure_si_chemin_contient):
                continue
            trouves.append((racine, f))
    return trouves


def couverture_image(page: Any) -> float:
    """Part de la surface de la page couverte par des objets image (0 a 1)."""
    largeur, hauteur = page.get_size()
    surface = largeur * hauteur
    if surface <= 0:
        return 0.0
    total = 0.0
    try:
        for obj in page.get_objects(filter=(pdfium_c.FPDF_PAGEOBJ_IMAGE,)):
            lire = getattr(obj, "get_bounds", None) or obj.get_pos
            gauche, bas, droite, haut = lire()
            total += max(0.0, droite - gauche) * max(0.0, haut - bas)
    except Exception:
        return 0.0
    return min(1.0, total / surface)


def statut_texte(texte: str, couverture: float, p: Parametres) -> dict[str, Any]:
    utiles = [c for c in texte if not c.isspace()]
    n = len(utiles)
    anormaux = sum(1 for c in utiles if c == "\ufffd" or 0xE000 <= ord(c) <= 0xF8FF or ord(c) < 32)
    alpha = sum(1 for c in utiles if c.isalpha())
    cid = len(RE_CID.findall(texte))
    r_anormal = anormaux / n if n else 0.0
    r_alpha = alpha / n if n else 0.0
    if n == 0:
        statut = "scan_sans_texte" if couverture >= 0.5 else "page_blanche_probable"
    elif n < p.seuil_tres_court:
        statut = "tres_court"
    elif r_anormal >= 0.02 or cid >= 3 or (n >= 50 and r_alpha < 0.4):
        statut = "corrompu"
    else:
        statut = "ok"
    return {
        "nb_caracteres": n,
        "ratio_anormaux": round(r_anormal, 4),
        "ratio_alpha": round(r_alpha, 3),
        "nb_cid": cid,
        "couverture_image": round(couverture, 3),
        "calque_ocr_probable": int(statut == "ok" and couverture >= 0.85),
        "statut_texte": statut,
    }


def type_document(statuts: list[str], seuil_corrompu: float = 0.3) -> str:
    hors_blanches = [s for s in statuts if s != "page_blanche_probable"]
    if not hors_blanches:
        return "sans_contenu"
    avec_texte = [s for s in hors_blanches if s in {"ok", "corrompu"}]
    if avec_texte and statuts.count("corrompu") / len(avec_texte) >= seuil_corrompu:
        return "natif_corrompu"
    part = len(avec_texte) / len(hors_blanches)
    if part >= 0.8:
        return "natif"
    if part <= 0.1:
        return "scanne" if statuts.count("scan_sans_texte") > 0 else "texte_insuffisant"
    return "mixte"


def analyser_pdf(chemin: Path, doc_id: str, rel: str, p: Parametres) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    lignes_pages: list[dict[str, Any]] = []
    ligne_doc: dict[str, Any] = {"doc_id": doc_id, "fichier": rel, "nature": "pdf"}
    t0 = time.perf_counter()
    pdf = pdfium.PdfDocument(str(chemin))
    ligne_doc["ouverture_ms"] = round((time.perf_counter() - t0) * 1000, 1)
    n_pages = len(pdf)
    ligne_doc["nb_pages"] = n_pages
    limite = n_pages if p.pages_j4_max is None else min(n_pages, p.pages_j4_max)
    statuts: list[str] = []
    temps_texte: list[float] = []
    for i in range(limite):
        page = pdf[i]
        t1 = time.perf_counter()
        texte = page.get_textpage().get_text_range()
        temps_texte.append((time.perf_counter() - t1) * 1000)
        mesures = statut_texte(texte, couverture_image(page), p)
        ligne = {"doc_id": doc_id, "page": i + 1, **mesures, "extraction_ms": round(temps_texte[-1], 1)}
        if i == 0:
            ligne_doc["couv_texte_ok"] = int(mesures["nb_caracteres"] >= 40)
            ligne_doc["couv_annee"] = int(bool(RE_ANNEE.search(texte)))
            ligne_doc["couv_mots_cles"] = int(bool(RE_MOTS_CLES.search(texte)))
        statuts.append(mesures["statut_texte"])
        lignes_pages.append(ligne)
        page.close()
    ligne_doc["pages_analysees"] = limite
    ligne_doc["type_document"] = type_document(statuts)
    for nom in PROBLEMES:
        ligne_doc[f"pages_{nom}"] = statuts.count(nom)
    ligne_doc["pages_problematiques"] = sum(statuts.count(n) for n in PROBLEMES)
    ligne_doc["extraction_ms_par_page"] = round(statistics.mean(temps_texte), 1) if temps_texte else 0.0
    # J5 : rendu des premieres pages
    rendues = []
    echelle = p.dpi_rendu / 72
    for i in range(min(n_pages, p.pages_rendu)):
        page = pdf[i]
        t2 = time.perf_counter()
        bitmap = page.render(scale=echelle, grayscale=True)
        image = bitmap.to_numpy()
        duree = (time.perf_counter() - t2) * 1000
        h, w = image.shape[:2]
        rendues.append(
            {
                "doc_id": doc_id,
                "page": i + 1,
                "largeur_px": w,
                "hauteur_px": h,
                "rotation_pdf": page.get_rotation(),
                "orientation": "portrait" if h >= w else "paysage",
                "format_a4": int(abs(max(h, w) / max(1, min(h, w)) - 1.414) <= 0.05),
                "page_blanche": int(float(np.mean(image < 200)) < 0.0005),
                "rendu_ms": round(duree, 1),
            }
        )
        page.close()
    pdf.close()
    ligne_doc["pages_rendues"] = len(rendues)
    return ligne_doc, lignes_pages, rendues


def analyser_image(chemin: Path, doc_id: str, rel: str) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    with Image.open(chemin) as im:
        w, h = im.size
        gris = np.asarray(im.convert("L"))
    ligne_doc = {
        "doc_id": doc_id,
        "fichier": rel,
        "nature": "image",
        "nb_pages": 1,
        "type_document": "image",
        "pages_rendues": 1,
    }
    rendue = {
        "doc_id": doc_id,
        "page": 1,
        "largeur_px": w,
        "hauteur_px": h,
        "rotation_pdf": 0,
        "orientation": "portrait" if h >= w else "paysage",
        "format_a4": int(abs(max(h, w) / max(1, min(h, w)) - 1.414) <= 0.05),
        "page_blanche": int(float(np.mean(gris < 200)) < 0.0005),
        "rendu_ms": 0.0,
    }
    return ligne_doc, [], [rendue]


def lire_csv(chemin: Path) -> list[dict[str, Any]]:
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


COLONNES = {
    "docs.csv": [
        "doc_id",
        "fichier",
        "nature",
        "ouverture_ms",
        "nb_pages",
        "pages_analysees",
        "type_document",
        "couv_texte_ok",
        "couv_annee",
        "couv_mots_cles",
        "pages_scan_sans_texte",
        "pages_tres_court",
        "pages_corrompu",
        "pages_problematiques",
        "extraction_ms_par_page",
        "pages_rendues",
    ],
    "pages_j4.csv": [
        "doc_id",
        "page",
        "nb_caracteres",
        "ratio_anormaux",
        "ratio_alpha",
        "nb_cid",
        "couverture_image",
        "calque_ocr_probable",
        "statut_texte",
        "extraction_ms",
    ],
    "rendu_j5.csv": ["doc_id", "page", "largeur_px", "hauteur_px", "rotation_pdf", "orientation", "format_a4", "page_blanche", "rendu_ms"],
    "echecs.csv": ["fichier", "nature", "erreur"],
}


def ajouter_csv(chemin: Path, lignes: list[dict[str, Any]]) -> None:
    if not lignes:
        return
    existe = chemin.exists()
    with chemin.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES[chemin.name], extrasaction="ignore", restval="")
        if not existe:
            w.writeheader()
        w.writerows(lignes)


def traiter(p: Parametres) -> dict[str, Any]:
    sortie = Path(p.dossier_sortie)
    sortie.mkdir(parents=True, exist_ok=True)
    f_docs, f_pages, f_rendu, f_echecs = (sortie / n for n in ("docs.csv", "pages_j4.csv", "rendu_j5.csv", "echecs.csv"))
    registre = RegistreIdentifiants(sortie.parent / FICHIER_REGISTRE)
    deja = {ligne["fichier"] for ligne in lire_csv(f_docs)} | {ligne["fichier"] for ligne in lire_csv(f_echecs)}
    fichiers = lister_fichiers(p)
    if p.echantillon_max is not None and len(fichiers) > p.echantillon_max:
        fichiers = sorted(random.Random(p.graine).sample(fichiers, p.echantillon_max))
    debut = time.time()
    arret = False
    for racine, f in fichiers:
        rel = f"{racine.name}/{f.relative_to(racine).as_posix()}"
        if rel in deja:
            continue
        if p.temps_max_minutes and (time.time() - debut) / 60 > p.temps_max_minutes:
            arret = True
            break
        try:
            doc_id = registre.identifiant(sha256_fichier(f))
            if f.suffix.lower() in EXT_PDF:
                ligne_doc, pages, rendues = analyser_pdf(f, doc_id, rel, p)
            else:
                ligne_doc, pages, rendues = analyser_image(f, doc_id, rel)
            ajouter_csv(f_pages, pages)
            ajouter_csv(f_rendu, rendues)
            ajouter_csv(f_docs, [ligne_doc])
        except Exception as exc:
            ajouter_csv(f_echecs, [{"fichier": rel, "nature": f.suffix.lower().lstrip("."), "erreur": type(exc).__name__}])
    registre.enregistrer()
    bilan = agreger(sortie, len(fichiers), arret)
    (sortie / "bilan_chiffre.json").write_text(json.dumps(bilan, ensure_ascii=False, indent=2), encoding="utf-8")
    return bilan


def agreger(sortie: Path, nb_selectionnes: int, interrompu: bool) -> dict[str, Any]:
    docs = lire_csv(sortie / "docs.csv")
    pages = lire_csv(sortie / "pages_j4.csv")
    rendu = lire_csv(sortie / "rendu_j5.csv")
    echecs = lire_csv(sortie / "echecs.csv")
    pdfs = [d for d in docs if d["nature"] == "pdf"]
    types = Counter(d["type_document"] for d in docs)
    statuts = Counter(ligne["statut_texte"] for ligne in pages)
    n_pages = len(pages)
    problematiques = sum(statuts[s] for s in PROBLEMES)
    docs_avec_probleme = sum(1 for d in pdfs if int(d.get("pages_problematiques") or 0) > 0)
    couv = [d for d in pdfs if "couv_texte_ok" in d and d["couv_texte_ok"] != ""]
    k_texte = sum(int(d["couv_texte_ok"]) for d in couv)
    k_annee = sum(int(d["couv_annee"]) for d in couv)
    k_mots = sum(int(d["couv_mots_cles"]) for d in couv)
    temps_ext = [float(ligne["extraction_ms"]) for ligne in pages]
    temps_rendu = [float(r["rendu_ms"]) for r in rendu if r["rendu_ms"] and float(r["rendu_ms"]) > 0]
    dims = Counter(f"{r['largeur_px']}x{r['hauteur_px']}" for r in rendu)
    ouverture = [float(d["ouverture_ms"]) for d in pdfs if d.get("ouverture_ms")]
    nb_total = len(docs) + len(echecs)
    return {
        "documents_selectionnes": nb_selectionnes,
        "documents_traites": nb_total,
        "interrompu_avant_la_fin": interrompu,
        "documents_ouverts": len(docs),
        "documents_en_echec": len(echecs),
        "echecs_par_type_erreur": dict(Counter(e["erreur"] for e in echecs)),
        "documents_par_type": dict(types),
        "pdf": len(pdfs),
        "images": sum(1 for d in docs if d["nature"] == "image"),
        "pages_analysees_j4": n_pages,
        "pages_par_statut": dict(statuts),
        "pages_problematiques": problematiques,
        "part_pages_problematiques": round(problematiques / n_pages, 4) if n_pages else 0.0,
        "documents_avec_page_problematique": docs_avec_probleme,
        "pages_calque_ocr_probable": sum(int(ligne["calque_ocr_probable"]) for ligne in pages),
        "couverture": {
            "documents": len(couv),
            "texte_present": [k_texte, wilson(k_texte, len(couv))],
            "annee_trouvee": [k_annee, wilson(k_annee, len(couv))],
            "mot_cle_memoire_trouve": [k_mots, wilson(k_mots, len(couv))],
        },
        "extraction_ms_par_page": {"mediane": centile(temps_ext, 0.5), "p95": centile(temps_ext, 0.95)},
        "j5_pages_rendues": len(rendu),
        "j5_dimensions_frequentes": dict(dims.most_common(5)),
        "j5_orientation": dict(Counter(r["orientation"] for r in rendu)),
        "j5_pages_avec_rotation_pdf": sum(1 for r in rendu if int(r["rotation_pdf"]) != 0),
        "j5_pages_non_a4": sum(1 for r in rendu if r["format_a4"] == "0"),
        "j5_pages_blanches": sum(int(r["page_blanche"]) for r in rendu),
        "j5_rendu_ms_par_page": {"mediane": centile(temps_rendu, 0.5), "p95": centile(temps_rendu, 0.95)},
        "j5_ouverture_ms": {"mediane": centile(ouverture, 0.5), "p95": centile(ouverture, 0.95)},
    }


def main(argv: list[str] | None = None) -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--entree", nargs="+", required=True, help="dossiers privés de PDF et d'images")
    analyseur.add_argument("--prive", type=Path, required=True, help="dossier privé ; les tableaux vont dans <prive>/controle_ingestion")
    analyseur.add_argument("--echantillon", type=int, help="nombre de documents tirés (défaut : tous)")
    analyseur.add_argument("--pages-max", type=int, help="pages lues par document pour J4 (défaut : toutes)")
    analyseur.add_argument("--temps-max-minutes", type=float, help="arrêt propre avant la fin d'une session Colab")
    a = analyseur.parse_args(argv)
    if RACINE_AXE1.parents[1] in a.prive.resolve().parents:
        raise SystemExit("refus : le dossier privé ne peut pas être dans le dépôt")
    p = Parametres(
        a.entree,
        str(a.prive / "controle_ingestion"),
        echantillon_max=a.echantillon,
        pages_j4_max=a.pages_max,
        temps_max_minutes=a.temps_max_minutes,
    )
    bilan = traiter(p)
    print(json.dumps(bilan, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
