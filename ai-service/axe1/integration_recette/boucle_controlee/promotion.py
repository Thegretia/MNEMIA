"""Porte de promotion d'un modèle réentraîné et file de vérification humaine.

Un modèle candidat n'est promu que s'il bat la version active sur le jeu de
référence figé (plus d'erreurs corrigées que d'erreurs introduites, test de
McNemar unilatéral) et s'il ne régresse sur aucun cas du jeu de régression
(cas déjà corrigés par un humain). Le réentraînement est planifié par script,
jamais déclenché par l'arrivée d'un document : un modèle qui se réentraîne
seul sur ses propres sorties amplifierait ses erreurs sans contrôle.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from scipy import stats

FUSEAU = ZoneInfo("Africa/Douala")
ALPHA = 0.05


def porte_de_promotion(
    verite_reference: Sequence[int],
    actif_reference: Sequence[int],
    candidat_reference: Sequence[int],
    verite_regression: Sequence[int],
    candidat_regression: Sequence[int],
) -> dict[str, Any]:
    """Décision de promotion à partir des prédictions des deux versions sur les mêmes documents."""
    corrigees = sum(1 for v, a, c in zip(verite_reference, actif_reference, candidat_reference, strict=True) if a != v and c == v)
    introduites = sum(1 for v, a, c in zip(verite_reference, actif_reference, candidat_reference, strict=True) if a == v and c != v)
    p = float(stats.binomtest(corrigees, corrigees + introduites, 0.5, alternative="greater").pvalue) if corrigees + introduites else 1.0
    regressions = sum(1 for v, c in zip(verite_regression, candidat_regression, strict=True) if v != c)
    autorisee = p < ALPHA and regressions == 0
    if regressions:
        motif = f"{regressions} régression(s) sur le jeu de régression"
    elif p >= ALPHA:
        motif = f"gain non significatif sur la référence (corrigées {corrigees}, introduites {introduites}, p = {p:.3f})"
    else:
        motif = "gain significatif sans régression"
    return {"autorisee": autorisee, "motif": motif, "corrigees": corrigees, "introduites": introduites, "p": p, "regressions": regressions}


def ajouter_a_la_file(fichier: Path, doc_id: str, page: int, motif: str, valeur: Any, confiance: float | None) -> None:
    """Ajoute une page à faible confiance à la file de vérification (JSON Lines)."""
    fichier.parent.mkdir(parents=True, exist_ok=True)
    entree = {
        "date": datetime.now(FUSEAU).isoformat(timespec="seconds"),
        "doc_id": doc_id,
        "page": page,
        "motif": motif,
        "valeur": valeur,
        "confiance": confiance,
        "statut": "a_verifier",
    }
    with fichier.open("a", encoding="utf-8") as flux:
        flux.write(json.dumps(entree, ensure_ascii=False) + "\n")


def enregistrer_correction(dossier: Path, doc_id: str, champ: str, ancienne: Any, nouvelle: Any, auteur: str) -> Path:
    """Correction versionnée : un fichier horodaté par correction, jamais modifié ensuite."""
    if not auteur.strip():
        raise PermissionError("une correction exige le nom de son auteur")
    horodatage = datetime.now(FUSEAU).strftime("%Y%m%dT%H%M%S%f")
    chemin = dossier / f"{horodatage}_{doc_id}_{champ}.json"
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = {"doc_id": doc_id, "champ": champ, "ancienne": ancienne, "nouvelle": nouvelle, "auteur": auteur, "date": horodatage}
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return chemin
