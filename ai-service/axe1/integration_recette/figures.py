"""Figures du rapport de l'axe 1, produites à partir des résultats mesurés.

Chaque figure est écrite en PNG à 300 dpi dans ``docs/figures`` ; les barres
d'erreur sont des intervalles de confiance à 95 %. Une figure dont les
résultats sources manquent est ignorée avec un message.
"""

from __future__ import annotations

import csv
from collections import defaultdict

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.ticker import FuncFormatter

from commun.config import RACINE_AXE1
from commun.fichiers_json import lire_json
from commun.journalisation import configurer_journal
from commun.statistiques import resumer

RESULTATS = RACINE_AXE1 / "resultats"
SORTIE = RACINE_AXE1 / "docs" / "figures"
DPI = 300
# Palette catégorielle validée pour la vision des couleurs déficiente, dans un ordre fixe.
COULEURS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
ENCRE = "#191919"
ENCRE_SECONDAIRE = "#666666"
journal = configurer_journal("figures")
# Virgule décimale sur les graduations numériques, selon la typographie française.
VIRGULE = FuncFormatter(lambda v, _: f"{v:g}".replace(".", ","))


def _style(axe: plt.Axes) -> None:
    axe.spines[["top", "right"]].set_visible(False)
    axe.spines[["left", "bottom"]].set_color(ENCRE_SECONDAIRE)
    axe.tick_params(colors=ENCRE_SECONDAIRE, labelcolor=ENCRE)
    axe.grid(axis="y", color="#e6e6e6", linewidth=0.6)
    axe.set_axisbelow(True)
    # Virgule décimale sur les graduations, selon la typographie française.
    axe.yaxis.set_major_formatter(VIRGULE)


def _virgule(valeur: float, decimales: int = 2) -> str:
    return f"{valeur:.{decimales}f}".replace(".", ",")


def _enregistrer(figure: plt.Figure, nom: str) -> None:
    SORTIE.mkdir(parents=True, exist_ok=True)
    chemin = SORTIE / nom
    figure.savefig(chemin, dpi=DPI, bbox_inches="tight", metadata={"Software": None})
    plt.close(figure)
    journal.info("figure écrite : %s", chemin)


def figure_courbe_apprentissage() -> None:
    analyse = lire_json(RESULTATS / "1_2_classification" / "analyse_classification.json")
    noms = {"tfidf_lr": "TF-IDF + RL", "gru": "GRU", "pixels_lr": "Pixels + RL", "mobilenetv3": "MobileNetV3-Small"}
    marqueurs = ["o", "s", "^", "D"]
    figure, axe = plt.subplots(figsize=(6.4, 3.8))
    for i, (cle, libelle) in enumerate(noms.items()):
        courbe = analyse["modeles"][cle]["courbe_apprentissage"]
        fractions = sorted(courbe, key=float)
        x = np.array([float(f) * 100 for f in fractions])
        moyenne = np.array([courbe[f]["moyenne"] for f in fractions])
        bas = moyenne - np.array([courbe[f]["ic_bas"] for f in fractions])
        haut = np.array([courbe[f]["ic_haut"] for f in fractions]) - moyenne
        # Décalage horizontal léger pour que les barres d'erreur superposées restent lisibles.
        decalage = (i - 1.5) * 1.2
        axe.errorbar(
            x + decalage,
            moyenne,
            yerr=[bas, haut],
            color=COULEURS[i],
            marker=marqueurs[i],
            markersize=5,
            linewidth=2,
            capsize=3,
            label=libelle,
        )
    axe.set_xlabel("Part de l'entraînement de chaque pli (%)")
    axe.set_ylabel("AUC ROC (sans unité)")
    axe.set_xticks([25, 50, 100])
    axe.set_ylim(0.4, 1.05)
    axe.legend(frameon=False, fontsize=8, loc="lower right")
    _style(axe)
    _enregistrer(figure, "figure_1_courbe_apprentissage.png")


def figure_pretraitement() -> None:
    fichier = RESULTATS / "1_4_extraction" / "pretraitement_exploration_par_page.csv"
    cer: dict[str, list[float]] = defaultdict(list)
    with fichier.open(encoding="utf-8") as flux:
        for ligne in csv.DictReader(flux):
            cer[ligne["variante"]].append(float(ligne["cer"]))
    variantes = sorted(cer, key=lambda v: resumer(cer[v]).moyenne)
    resumes = [resumer(cer[v]) for v in variantes]
    figure, axe = plt.subplots(figsize=(6.4, 3.6))
    y = np.arange(len(variantes))
    moyennes = np.array([r.moyenne for r in resumes])
    erreurs = [moyennes - np.array([max(r.ic_bas, 0.0) for r in resumes]), np.array([r.ic_haut for r in resumes]) - moyennes]
    axe.errorbar(moyennes, y, xerr=erreurs, fmt="o", color=COULEURS[0], markersize=5, capsize=3, linewidth=1.5)
    axe.set_xlabel(f"CER moyen par page (sans unité), n = {resumes[0].n} pages")
    _style(axe)
    axe.set_yticks(y, [v.replace("_", " + ") for v in variantes], fontsize=8)
    axe.invert_yaxis()
    axe.xaxis.set_major_formatter(VIRGULE)
    axe.grid(axis="x", color="#e6e6e6", linewidth=0.6)
    axe.grid(axis="y", visible=False)
    _enregistrer(figure, "figure_2_pretraitement_cer.png")


def figure_marge() -> None:
    marge = lire_json(RESULTATS / "1_4_extraction" / "marge_recadrage.json")
    cles = sorted(marge["marges"], key=float)
    figure, axe = plt.subplots(figsize=(4.8, 3.4))
    for i, cle in enumerate(cles):
        p = marge["marges"][cle]["exactitude"]
        n = marge["marges"][cle]["n_champs"]
        # Intervalle de Wilson, adapté aux proportions proches de 1.
        z = 1.96
        centre = (p + z * z / (2 * n)) / (1 + z * z / n)
        demi = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        axe.errorbar(i, p, yerr=[[p - (centre - demi)], [centre + demi - p]], fmt="o", color=COULEURS[0], capsize=3, markersize=5)
        axe.annotate(_virgule(p, 3), (i, p), textcoords="offset points", xytext=(8, -3), fontsize=8, color=ENCRE)
    axe.set_xticks(range(len(cles)), [_virgule(float(c), 3) for c in cles])
    axe.set_xlim(-0.5, len(cles) - 0.5)
    axe.set_xlabel("Marge ajoutée de chaque côté (fraction de la hauteur de page)")
    axe.set_ylabel(f"Champs exacts (proportion), n = {marge['marges'][cles[0]]['n_champs']}")
    _style(axe)
    _enregistrer(figure, "figure_3_marge_recadrage.png")


def figure_detection() -> None:
    fichier = RESULTATS / "1_3_detection" / "comparaison_detecteurs.json"
    if not fichier.exists():
        journal.warning("comparaison des détecteurs absente : figure 4 ignorée")
        return
    comparaison = lire_json(fichier)
    validation = comparaison["n_validation"]
    methodes = [nom for nom, m in comparaison["methodes"].items() if "map50" in m]
    figure, axe = plt.subplots(figsize=(6.4, 3.4))
    for i, nom in enumerate(methodes):
        valeur = comparaison["methodes"][nom]["map50"]
        ic = comparaison["methodes"][nom].get("ic95_bootstrap")
        if ic:
            axe.errorbar(i, valeur, yerr=[[valeur - ic[0]], [ic[1] - valeur]], fmt="o", color=COULEURS[0], capsize=3, markersize=5)
        else:
            axe.plot(i, valeur, "o", color=COULEURS[0], markersize=5)
        axe.annotate(_virgule(valeur, 3), (i, valeur), textcoords="offset points", xytext=(7, -3), fontsize=8, color=ENCRE)
    axe.axhline(0.40, color=ENCRE_SECONDAIRE, linewidth=1, linestyle="--")
    axe.annotate("objectif O2 : 0,40", (len(methodes) - 0.6, 0.41), fontsize=8, color=ENCRE_SECONDAIRE, ha="right")
    axe.set_xticks(range(len(methodes)), [m.replace("_", " ") for m in methodes], fontsize=7, rotation=20, ha="right")
    axe.set_xlim(-0.5, len(methodes) - 0.5)
    axe.set_ylim(0, 1.05)
    axe.set_ylabel(f"mAP à IoU 0,5 (sans unité), n = {validation} couvertures")
    _style(axe)
    _enregistrer(figure, "figure_4_detection_map.png")


def main() -> None:
    plt.rcParams.update({"font.size": 9, "font.family": "DejaVu Sans", "axes.formatter.use_locale": False})
    plt.rcParams["axes.formatter.useoffset"] = False
    for fabrique in (figure_courbe_apprentissage, figure_pretraitement, figure_marge, figure_detection):
        fabrique()


if __name__ == "__main__":
    main()
