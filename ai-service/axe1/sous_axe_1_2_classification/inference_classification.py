"""Inférence commune de la classification, robuste aux modalités absentes (tâche J2 de DJONTU).

Une seule fonction de décision sert au pipeline, à l'évaluation et aux tests :

- image et texte présents : score fusionné, seuil de fusion ;
- texte absent ou trop court (scan illisible, PDF sans texte) : score de l'image seule, avec son propre seuil ;
- image absente (rendu impossible) : score du texte seul, avec son propre seuil (à défaut, celui de la fusion) ;
- aucune modalité : erreur explicite, le document part dans le journal des erreurs.

``traiter_lot`` isole chaque document : un PDF corrompu produit une ligne d'erreur
et le lot continue.
"""

from __future__ import annotations

import math
import traceback
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from commun.contrats import label_predit
from commun.corpus import RegistreIdentifiants, doc_id_depuis_nom
from commun.hachage import sha256_fichier

LONGUEUR_MIN_TEXTE = 20
DECIMALES = 4  # cahier des charges, section 8.2


class AucuneModalite(ValueError):
    """Ni l'image ni le texte du document ne sont exploitables."""


@dataclass(frozen=True)
class ParametresDecision:
    poids_image: float
    seuil: float
    seuil_image_seule: float
    seuil_texte_seul: float | None = None
    # Calibration de Platt (a, b) de chaque branche, appliquée avant la fusion ; (1, 0) = score brut.
    platt_image: tuple[float, float] = (1.0, 0.0)
    platt_texte: tuple[float, float] = (1.0, 0.0)


def calibrer(score: float, platt: tuple[float, float]) -> float:
    if platt == (1.0, 0.0):
        return score
    p = min(max(score, 1e-6), 1 - 1e-6)
    return 1.0 / (1.0 + math.exp(-(platt[0] * math.log(p / (1 - p)) + platt[1])))


def texte_exploitable(texte: str | None, longueur_min: int = LONGUEUR_MIN_TEXTE) -> bool:
    return texte is not None and len(texte.strip()) >= longueur_min


def decider(score_image: float | None, score_texte: float | None, p: ParametresDecision) -> dict[str, Any]:
    """Bloc ``classification`` du contrat predictions.json pour les modalités disponibles."""
    modalites = [nom for nom, score in (("image", score_image), ("texte", score_texte)) if score is not None]
    if score_image is not None:
        score_image = calibrer(score_image, p.platt_image)
    if score_texte is not None:
        score_texte = calibrer(score_texte, p.platt_texte)
    if score_image is not None and score_texte is not None:
        fusion, seuil = p.poids_image * score_image + (1 - p.poids_image) * score_texte, p.seuil
    elif score_image is not None:
        fusion, seuil = score_image, p.seuil_image_seule
    elif score_texte is not None:
        fusion, seuil = score_texte, p.seuil if p.seuil_texte_seul is None else p.seuil_texte_seul
    else:
        raise AucuneModalite("ni image ni texte exploitables")
    return {
        "score_cnn": None if score_image is None else round(score_image, DECIMALES),
        "score_texte": None if score_texte is None else round(score_texte, DECIMALES),
        "score_fusion": round(fusion, DECIMALES),
        "seuil": round(seuil, DECIMALES),
        "label_predit": label_predit(fusion, seuil),
        "modalites": modalites,
    }


def traiter_lot(
    chemins: Iterable[Path],
    traiter: Callable[[str, Path], dict[str, Any]],
    journaliser: Callable[[str], None] | None = None,
    registre: RegistreIdentifiants | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, str]]]:
    """Applique ``traiter(doc_id, chemin)`` à chaque PDF ; une exception n'arrête jamais le lot.

    ``doc_id`` : l'identifiant de la chaîne lu dans le nom du fichier (``MNM-000012.pdf``) ; à défaut,
    celui du registre privé s'il est fourni (document réel) ; sinon le document est rejeté dans les erreurs
    (``IdentifiantHorsContrat``), jamais traité sous un nom de fichier."""
    resultats: list[dict[str, Any]] = []
    erreurs: list[dict[str, str]] = []
    vus: set[str] = set()
    for chemin in sorted(chemins):
        doc_id = doc_id_depuis_nom(chemin.name)
        if doc_id is None and registre is not None:
            doc_id = registre.identifiant(sha256_fichier(chemin))
        if doc_id is None or doc_id in vus:
            motif = "nom sans identifiant MNM-XXXXXX" if doc_id is None else "identifiant déjà traité dans ce lot"
            erreurs.append(
                {"doc_id": doc_id or "", "fichier": chemin.name, "erreur": "IdentifiantHorsContrat", "message": motif, "trace": ""}
            )
            if journaliser:
                journaliser(f"{chemin.name} ignoré : {motif}")
            continue
        vus.add(doc_id)
        try:
            resultats.append(traiter(doc_id, chemin))
        except Exception as erreur:  # on garde le lot vivant et on trace la cause
            ligne = {
                "doc_id": doc_id,
                "fichier": chemin.name,
                "erreur": type(erreur).__name__,
                "message": str(erreur)[:500],
                "trace": traceback.format_exc(limit=3)[-1500:],
            }
            erreurs.append(ligne)
            if journaliser:
                journaliser(f"{doc_id} ignoré : {ligne['erreur']} : {ligne['message']}")
    return resultats, erreurs
