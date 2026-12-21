"""Benchmark reproductible du temps d'OCR de Tesseract et d'EasyOCR, sans GPU (sous-axe 1.4).

Question posée : combien de temps chaque moteur met-il pour lire une page de garde sur
un CPU ordinaire, et cet écart est-il compatible avec l'objectif O5 (au plus 30 s par page) ?

Protocole, justifié dans ``docs/1_4_extraction/benchmark_ocr.md`` :

1. Le CPU est forcé et le nombre de fils fixé (défaut 1) avant tout import de PyTorch.
2. Le jeu de pages est synthétique et déterministe (graine fixée), ou lu dans un dossier.
3. Le premier appel de chaque moteur est mesuré à part (démarrage à froid, chargement des
   modèles d'EasyOCR), puis ``--echauffement`` appels sont écartés.
4. Deux modes sont chronométrés : ``zones`` (les quatre recadrages d'une couverture, comme le
   pipeline) et ``page_entiere`` (borne pessimiste).
5. Chaque mesure est répétée ``--repetitions`` fois, en alternant les pages ; on retient la
   médiane des répétitions par page, puis on résume sur les pages (qui sont les unités
   indépendantes), pour ne pas gonfler artificiellement la précision.
6. Les mesures brutes (CSV), les agrégats (JSON), la machine, les versions, la graine et les
   empreintes du jeu sont enregistrés. Aucun texte lu n'est écrit dans les résultats.

Usage : ``python -m sous_axe_1_4_extraction.benchmark_ocr [--pages 10] [--repetitions 3]``.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import math
import subprocess
import sys
import textwrap
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from commun.config import RACINE_AXE1, RACINE_DEPOT, charger_configuration
from commun.fichiers_json import ecrire_json
from commun.graines import fixer_graines
from commun.hachage import sha256_texte
from commun.journalisation import configurer_journal
from commun.metriques import taux_erreur_caracteres
from commun.statistiques import resumer, wilcoxon_apparie
from sous_axe_1_4_extraction.environnement_ocr import diagnostic_complet, forcer_cpu
from sous_axe_1_4_extraction.ocr import MoteurOCR, creer_moteur

journal = configurer_journal("benchmark_ocr")
DOSSIER_RESULTATS = RACINE_AXE1 / "resultats" / "1_4_extraction"
LARGEUR_PAGE, HAUTEUR_PAGE = 1654, 2339  # A4 à 200 dpi, la résolution d'OCR du pipeline
MARGE_ZONE = 20  # pixels ajoutés autour de chaque zone, pour absorber la légère rotation simulée
CHAMPS = ("theme", "auteurs", "encadrants", "annee")
PRENOMS = ["Aïcha", "Brice", "Chantal", "Dieudonné", "Estelle", "Fabrice", "Grâce", "Hervé", "Inès", "Jean-Paul", "Karelle", "Landry"]
NOMS = ["NKOULOU", "MBARGA", "TCHOUA", "ESSOMBA", "FOTSO", "ABENA", "NGASSA", "BELLA", "KAMDEM", "OWONA", "MANGA", "NOUMEN"]
SUJETS = ["la détection de fraude", "la gestion des stocks", "le suivi des patients", "l'irrigation agricole", "la sécurité des réseaux"]
METHODES = ["Réseau de neurones convolutif", "Application mobile", "Plateforme web", "Système embarqué", "Modèle récurrent"]


@dataclass(frozen=True)
class PageBenchmark:
    page_id: str
    image: np.ndarray
    zones: dict[str, tuple[int, int, int, int]]  # vide pour une page lue dans un dossier
    verite: dict[str, str]


def generer_page(indice: int, graine: int, degrader: bool = True) -> PageBenchmark:
    """Couverture fictive déterministe : mêmes ``indice`` et ``graine``, même contenu textuel."""
    generateur = np.random.default_rng([graine, indice])
    choix = [int(x) for x in generateur.integers(0, 10_000, size=12)]

    def personne(k: int) -> str:
        return f"{NOMS[choix[k] % len(NOMS)]} {PRENOMS[choix[k + 1] % len(PRENOMS)]}"

    verite = {
        "theme": f"{METHODES[choix[0] % 5]} pour {SUJETS[choix[1] % 5]} dans les établissements camerounais",
        "auteurs": "\n".join([personne(2), personne(4)]),
        "encadrants": "\n".join([f"Dr {personne(6)}", f"Pr {personne(8)}"]),
        "annee": str(2008 + choix[10] % 19),
    }
    image = Image.new("L", (LARGEUR_PAGE, HAUTEUR_PAGE), 255)
    dessin = ImageDraw.Draw(image)
    tailles = {"theme": 52, "auteurs": 40, "encadrants": 40, "annee": 44}
    ordonnees = {"theme": 650, "auteurs": 1250, "encadrants": 1650, "annee": 2050}
    zones: dict[str, tuple[int, int, int, int]] = {}
    for champ in CHAMPS:
        texte = "\n".join(textwrap.wrap(verite[champ], width=42)) if champ == "theme" else verite[champ]
        police = ImageFont.load_default(size=tailles[champ])
        boite = dessin.multiline_textbbox((160, ordonnees[champ]), texte, font=police, spacing=14)
        dessin.multiline_text((160, ordonnees[champ]), texte, fill=0, font=police, spacing=14)
        zones[champ] = (
            max(0, int(boite[0]) - MARGE_ZONE),
            max(0, int(boite[1]) - MARGE_ZONE),
            min(LARGEUR_PAGE, int(boite[2]) + MARGE_ZONE),
            min(HAUTEUR_PAGE, int(boite[3]) + MARGE_ZONE),
        )
    verite["theme"] = " ".join(verite["theme"].split())
    if degrader:
        angle = float(generateur.uniform(-0.4, 0.4))
        image = image.rotate(angle, resample=Image.Resampling.BILINEAR, fillcolor=255)
        bruit = generateur.normal(0, 8, size=(HAUTEUR_PAGE, LARGEUR_PAGE))
        tableau = np.clip(np.asarray(image, dtype=np.float64) + bruit, 0, 255).astype(np.uint8)
    else:
        tableau = np.asarray(image)
    return PageBenchmark(f"synth_{indice:03d}", tableau, zones, verite)


def charger_dossier(dossier: Path, limite: int) -> list[PageBenchmark]:
    """Pages entières lues dans un dossier d'images ; pas de zones ni de vérité : seul le mode page_entiere est mesuré."""
    fichiers = sorted(p for p in dossier.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg"})[:limite]
    if not fichiers:
        raise FileNotFoundError(f"aucune image PNG ou JPEG dans {dossier}")
    return [PageBenchmark(f.stem, np.asarray(Image.open(f).convert("L")), {}, {}) for f in fichiers]


def empreintes_jeu(pages: list[PageBenchmark]) -> dict[str, str]:
    """Empreintes du jeu. Celle des vérités est stable ; celle des pixels peut varier avec la version de Pillow (police)."""
    images = hashlib.sha256()
    for page in pages:
        images.update(page.page_id.encode("utf-8"))
        images.update(page.image.tobytes())
    verites = sha256_texte("\n".join(f"{p.page_id}|{sorted(p.verite.items())}" for p in pages))
    return {"images_sha256": images.hexdigest(), "verites_sha256": verites}


CPU_ENFANTS_MESURE = importlib.util.find_spec("resource") is not None  # absent sous Windows


def temps_cpu() -> float:
    """Temps CPU du processus et, quand le système le permet, de ses sous-processus (Tesseract)."""
    total = time.process_time()
    if CPU_ENFANTS_MESURE:
        import resource

        enfants = resource.getrusage(resource.RUSAGE_CHILDREN)
        total += enfants.ru_utime + enfants.ru_stime
    return total


def mesurer(fonction: Callable[..., Any], *arguments: Any) -> tuple[float, float, Any]:
    """Renvoie (temps écoulé, temps CPU, résultat) de ``fonction(*arguments)``."""
    debut_cpu, debut = temps_cpu(), time.perf_counter()
    sortie = fonction(*arguments)
    return time.perf_counter() - debut, temps_cpu() - debut_cpu, sortie


def lire_zones(moteur: MoteurOCR, page: PageBenchmark) -> dict[str, str]:
    textes = {}
    for champ, (x0, y0, x1, y1) in page.zones.items():
        textes[champ] = moteur.reconnaitre(np.ascontiguousarray(page.image[y0:y1, x0:x1])).texte
    return textes


def lire_page(moteur: MoteurOCR, page: PageBenchmark) -> str:
    return moteur.reconnaitre(page.image).texte


def cer_moyen(verite: dict[str, str], lus: dict[str, str]) -> float:
    return float(np.mean([taux_erreur_caracteres(verite[c], lus[c]) for c in CHAMPS]))


def benchmarker_moteur(moteur: MoteurOCR, pages: list[PageBenchmark], repetitions: int, echauffement: int) -> dict[str, Any]:
    """Mesure un moteur déjà instancié. Renvoie ``premier_appel_s`` et la liste des mesures brutes."""
    echantillon = pages[0]
    premier, _, _ = mesurer(lire_page if not echantillon.zones else lire_zones, moteur, echantillon)
    for _ in range(echauffement):
        mesurer(lire_page if not echantillon.zones else lire_zones, moteur, echantillon)
    mesures: list[dict[str, Any]] = []
    cer_par_page: dict[str, float] = {}
    for repetition in range(repetitions):
        for page in pages:
            if page.zones:
                ecoule, cpu, lus = mesurer(lire_zones, moteur, page)
                cer = cer_moyen(page.verite, lus)
                cer_par_page.setdefault(page.page_id, cer)  # l'OCR est déterministe : la première répétition suffit
                mesures.append(_ligne(moteur.nom, "zones", page.page_id, repetition, ecoule, cpu, cer))
            ecoule, cpu, _ = mesurer(lire_page, moteur, page)
            mesures.append(_ligne(moteur.nom, "page_entiere", page.page_id, repetition, ecoule, cpu, None))
    return {
        "premier_appel_s": premier,
        "mesures": mesures,
        "cer_zones_moyen": float(np.mean(list(cer_par_page.values()))) if cer_par_page else None,
    }


def _ligne(moteur: str, mode: str, page_id: str, repetition: int, ecoule: float, cpu: float, cer: float | None) -> dict[str, Any]:
    return {"moteur": moteur, "mode": mode, "page_id": page_id, "repetition": repetition, "ecoule_s": ecoule, "cpu_s": cpu, "cer": cer}


def _propre(valeur: Any) -> Any:
    """Remplace les NaN par None : JSON n'a pas de NaN."""
    if isinstance(valeur, dict):
        return {k: _propre(v) for k, v in valeur.items()}
    if isinstance(valeur, float) and math.isnan(valeur):
        return None
    return valeur


def medianes_par_page(mesures: list[dict[str, Any]], mode: str, cle: str) -> dict[str, float]:
    par_page: dict[str, list[float]] = {}
    for m in mesures:
        if m["mode"] == mode:
            par_page.setdefault(m["page_id"], []).append(m[cle])
    return {page: float(np.median(v)) for page, v in par_page.items()}


def agreger(mesures: list[dict[str, Any]], mode: str, cle: str) -> dict[str, Any]:
    """Médiane des répétitions par page, puis résumé sur les pages (unités indépendantes)."""
    medianes = list(medianes_par_page(mesures, mode, cle).values())
    if not medianes:
        return {}
    par_page: dict[str, list[float]] = {}
    for m in mesures:
        if m["mode"] == mode:
            par_page.setdefault(m["page_id"], []).append(m[cle])
    cv = [float(np.std(v, ddof=1) / np.mean(v)) for v in par_page.values() if len(v) > 1 and np.mean(v) > 0]
    resultat = asdict(resumer(medianes))
    resultat.update(
        mediane=float(np.median(medianes)),
        p95=float(np.percentile(medianes, 95)),
        min=float(np.min(medianes)),
        max=float(np.max(medianes)),
        cv_repetitions_moyen=float(np.mean(cv)) if cv else None,
    )
    return _propre(resultat)


def synthese_moteur(resultat: dict[str, Any]) -> dict[str, Any]:
    mesures = resultat["mesures"]
    synthese: dict[str, Any] = {"statut": "ok", "premier_appel_s": round(resultat["premier_appel_s"], 4)}
    for mode in ("zones", "page_entiere"):
        if any(m["mode"] == mode for m in mesures):
            synthese[mode] = {"ecoule_s": agreger(mesures, mode, "ecoule_s"), "cpu_s": agreger(mesures, mode, "cpu_s")}
    if resultat["cer_zones_moyen"] is not None:
        synthese["cer_zones_moyen"] = resultat["cer_zones_moyen"]
    return synthese


def comparer(mesures: list[dict[str, Any]], mode: str) -> dict[str, Any] | None:
    """Rapport de temps EasyOCR sur Tesseract et test de Wilcoxon apparié sur les médianes par page."""
    t = medianes_par_page([m for m in mesures if m["moteur"] == "tesseract"], mode, "ecoule_s")
    e = medianes_par_page([m for m in mesures if m["moteur"] == "easyocr"], mode, "ecoule_s")
    communes = sorted(set(t) & set(e))
    if not communes:
        return None
    a, b = [e[p] for p in communes], [t[p] for p in communes]
    return {
        "n_pages": len(communes),
        "rapport_easyocr_sur_tesseract": float(np.mean(a) / np.mean(b)),
        "wilcoxon_p_bilateral": wilcoxon_apparie(a, b),
    }


def disponibilite(nom: str, diagnostic: dict[str, Any]) -> tuple[bool, str | None]:
    d = diagnostic[nom]
    return bool(d["disponible"]), d.get("probleme")


def objectif_o5(moteurs: dict[str, Any], cible_s: float) -> dict[str, Any]:
    """Verdict sur le temps écoulé : c'est ce que l'utilisateur attend, CPU des sous-processus compris ou non."""
    verdict: dict[str, Any] = {"cible_s_par_page": cible_s, "critere": "maximum des médianes par page, temps écoulé"}
    for nom, m in moteurs.items():
        if m.get("statut") != "ok":
            continue
        verdict[nom] = {}
        for mode in ("zones", "page_entiere"):
            if mode in m:
                maximum = m[mode]["ecoule_s"]["max"]
                verdict[nom][mode] = {"max_s": maximum, "atteint": maximum <= cible_s, "marge_x": cible_s / maximum if maximum else None}
    return verdict


def commit_courant() -> str | None:
    try:
        sortie = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=RACINE_DEPOT, capture_output=True, text=True, timeout=10, check=True
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return sortie.stdout.strip() or None


def ecrire_csv(chemin: Path, mesures: list[dict[str, Any]]) -> None:
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as flux:
        auteur = csv.DictWriter(
            flux, fieldnames=["moteur", "mode", "page_id", "repetition", "ecoule_s", "cpu_s", "cer"], lineterminator="\n"
        )
        auteur.writeheader()
        auteur.writerows({**m, "ecoule_s": round(m["ecoule_s"], 5), "cpu_s": round(m["cpu_s"], 5)} for m in mesures)


def _f(valeur: float | None, chiffres: int = 3) -> str:
    return "n.d." if valeur is None else f"{valeur:.{chiffres}f}".replace(".", ",")


def ecrire_markdown(chemin: Path, rapport: dict[str, Any]) -> None:
    """Tableau de synthèse prêt à coller dans le compte rendu (virgule décimale)."""
    lignes = [
        "# Benchmark OCR sur CPU",
        "",
        f"Date UTC {rapport['date_utc']}, commit {rapport['commit'] or 'inconnu'}, graine {rapport['graine']}, "
        f"{rapport['parametres']['fils']} fil(s), machine {rapport['environnement']['machine']['processeur']}.",
        "",
        "| Moteur | Mode | Pages | Médiane (s) | IC à 95 % (s) | p95 (s) | Max (s) | 1er appel (s) | O5 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for nom, m in rapport["moteurs"].items():
        if m.get("statut") != "ok":
            lignes.append(f"| {nom} | indisponible | | | | | | | {m.get('raison', '')} |")
            continue
        for mode in ("zones", "page_entiere"):
            if mode in m:
                s = m[mode]["ecoule_s"]
                atteint = rapport["objectif_o5"][nom][mode]["atteint"]
                lignes.append(
                    f"| {nom} | {mode} | {s['n']} | {_f(s['mediane'])} | {_f(s['ic_bas'])} à {_f(s['ic_haut'])} | "
                    f"{_f(s['p95'])} | {_f(s['max'])} | {_f(m['premier_appel_s'])} | {'atteint' if atteint else 'non atteint'} |"
                )
    lignes.append("")
    chemin.write_text("\n".join(lignes), encoding="utf-8")


def executer_benchmark(
    moteurs: list[str], pages: list[PageBenchmark], repetitions: int, echauffement: int, fils: int, graine: int, source: str, degrader: bool
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    config = charger_configuration()
    e = config.section("extraction")
    diagnostic = diagnostic_complet(e["langue_tesseract"], fils)
    resultats: dict[str, Any] = {}
    toutes: list[dict[str, Any]] = []
    for nom in moteurs:
        ok, raison = disponibilite(nom, diagnostic)
        if not ok:
            journal.warning("%s indisponible : %s", nom, raison)
            resultats[nom] = {"statut": "indisponible", "raison": raison}
            continue
        try:
            moteur = creer_moteur(nom, e["langue_tesseract"], e["psm_tesseract"], tuple(e["langues_easyocr"]))
            journal.info("%s : %d pages, %d répétitions, %d échauffement(s)", nom, len(pages), repetitions, echauffement)
            brut = benchmarker_moteur(moteur, pages, repetitions, echauffement)
        except Exception as erreur:  # un moteur en échec ne doit pas faire perdre la mesure de l'autre
            journal.exception("%s en échec", nom)
            resultats[nom] = {"statut": "echec", "raison": f"{type(erreur).__name__} : {erreur}"}
            continue
        resultats[nom] = synthese_moteur(brut)
        toutes.extend(brut["mesures"])
        journal.info("%s : médiane zones %s s", nom, _f(resultats[nom].get("zones", {}).get("ecoule_s", {}).get("mediane")))
    rapport: dict[str, Any] = {
        "schema_version": "1.0",
        "tache": "1.4 benchmark OCR CPU",
        "date_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "commit": commit_courant(),
        "graine": graine,
        "parametres": {
            "pages": len(pages),
            "repetitions": repetitions,
            "echauffement": echauffement,
            "fils": fils,
            "psm_tesseract": e["psm_tesseract"],
            "langue_tesseract": e["langue_tesseract"],
            "langues_easyocr": e["langues_easyocr"],
        },
        "jeu": {
            "source": source,
            "degradation_simulee": degrader if source == "synthetique" else None,
            "taille_page_px": [int(pages[0].image.shape[1]), int(pages[0].image.shape[0])],
            **empreintes_jeu(pages),
        },
        "mesure": {"metrique_de_reference": "temps écoulé", "cpu_enfants_mesure": CPU_ENFANTS_MESURE},
        "environnement": diagnostic,
        "moteurs": resultats,
        "comparaison": {mode: comparer(toutes, mode) for mode in ("zones", "page_entiere")},
        "objectif_o5": objectif_o5(resultats, float(e["temps_cible_s_par_page"])),
    }
    return rapport, toutes


def main() -> int:
    analyseur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    analyseur.add_argument("--moteurs", nargs="+", choices=["tesseract", "easyocr"], default=["tesseract", "easyocr"])
    analyseur.add_argument("--pages", type=int, default=10, help="nombre de pages (défaut 10)")
    analyseur.add_argument("--repetitions", type=int, default=3, help="répétitions par page (défaut 3)")
    analyseur.add_argument("--echauffement", type=int, default=2, help="appels écartés après le premier (défaut 2)")
    analyseur.add_argument("--fils", type=int, default=1, help="fils de calcul (défaut 1)")
    analyseur.add_argument(
        "--graine", type=int, default=None, help="graine du jeu synthétique (défaut : graine globale de la configuration)"
    )
    analyseur.add_argument("--entree", type=Path, default=None, help="dossier d'images PNG ou JPEG (mode page_entiere seulement)")
    analyseur.add_argument("--propre", action="store_true", help="pages synthétiques sans rotation ni bruit")
    analyseur.add_argument("--sortie", type=Path, default=DOSSIER_RESULTATS)
    arguments = analyseur.parse_args()
    forcer_cpu(arguments.fils)
    config = charger_configuration()
    graine = arguments.graine if arguments.graine is not None else config.section("projet")["graine_globale"]
    fixer_graines(graine)
    if arguments.entree:
        pages, source = charger_dossier(arguments.entree, arguments.pages), "dossier"
    else:
        pages, source = [generer_page(i, graine, not arguments.propre) for i in range(arguments.pages)], "synthetique"
    rapport, mesures = executer_benchmark(
        arguments.moteurs, pages, arguments.repetitions, arguments.echauffement, arguments.fils, graine, source, not arguments.propre
    )
    ecrire_json(arguments.sortie / "benchmark_ocr_cpu.json", rapport)
    ecrire_csv(arguments.sortie / "benchmark_ocr_mesures.csv", mesures)
    ecrire_markdown(arguments.sortie / "benchmark_ocr_cpu.md", rapport)
    journal.info("résultats écrits dans %s", arguments.sortie)
    return 0 if any(m.get("statut") == "ok" for m in rapport["moteurs"].values()) else 1


if __name__ == "__main__":
    sys.exit(main())
