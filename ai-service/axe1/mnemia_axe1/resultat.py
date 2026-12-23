"""Mise en forme du résultat pour le backend.

Les noms suivent le code de l'axe 2 : statuts de ``JobStatus``, colonnes d'``ExtractionResult``, arguments de
``create_memory``, états de champ de l'écran de revue. Un champ non trouvé vaut ``None`` ou une liste vide (RG06).
"""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from mnemia_axe1.confiance import etat, fiabilite, signaux

CONTRACT_VERSION = "1.0"

SUCCEEDED, NOT_RECOGNIZED, FAILED = "succeeded", "not_recognized", "failed"
CHAMPS = {"theme": "theme", "authors": "auteurs", "supervisors": "encadrants", "year": "annee", "abstract": "resume"}
ZONES = {"THEME": "theme", "AUTEURS": "authors", "ENCADRANTS": "supervisors", "ANNEE": "year"}
SOURCES = {"natif": "native_text", "ocr_tesseract": "ocr"}
# Colonnes du backend : people.full_name accepte 180 caractères, MemoryUpdate.year va de 1900 à 2100.
LONGUEUR_MAX_NOM = 180
ANNEES = range(1900, 2101)
# PostgreSQL refuse le caractère nul ; les autres caractères de contrôle et les demi-codets n'ont pas de sens dans une fiche.
INTERDITS = re.compile("[\x00-\x08\x0b\x0e-\x1f\x7f\ud800-\udfff]")


class TechnicalError(RuntimeError):
    """Panne du service (Tesseract absent, poids illisibles, erreur imprévue) : la tâche peut être relancée."""


class DocumentError(Exception):
    """Le document lui-même est en cause : relancer la tâche donnerait le même résultat."""

    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.code, self.message, self.details = code, message, details


def propre(texte: str) -> str:
    """Texte enregistrable en base ; le saut de page qui sépare deux colonnes devient un saut de ligne."""
    return INTERDITS.sub("", texte.replace("\f", "\n").replace("\r\n", "\n").replace("\r", "\n")).strip()


def _jetons(texte: str) -> set[str]:
    simple = unicodedata.normalize("NFKD", texte.casefold())
    return set(re.findall(r"[a-z0-9]+", "".join(c for c in simple if not unicodedata.combining(c))))


def texte_source(nom: str, brut: str) -> str | None:
    """Ligne exacte où le nom a été lu, avec la suivante quand le nom est coupé ; None si elle n'est pas retrouvée."""
    attendus = _jetons(nom)
    if not attendus:
        return None
    lignes = [ligne.strip() for ligne in propre(brut).splitlines() if ligne.strip()]
    for largeur in (1, 2):
        for i in range(len(lignes) - largeur + 1):
            bloc = "\n".join(lignes[i : i + largeur])
            if attendus <= _jetons(bloc):
                return bloc
    return None


def _personnes(noms: list[str], brut: str) -> list[dict[str, str | None]]:
    gardes = [n for n in (propre(nom) for nom in noms) if n and len(n) <= LONGUEUR_MAX_NOM]
    return [{"full_name": nom, "source_text": texte_source(nom, brut)} for nom in gardes]


def _annee(valeur: str) -> int | None:
    return int(valeur) if valeur.isdigit() and int(valeur) in ANNEES else None


def _zones(prediction: dict[str, Any], couverture: dict[str, Any]) -> list[dict[str, Any]]:
    """Zones en fraction de page, [x, y, largeur, hauteur], comme le composant PageGarde de l'axe 3."""
    largeur, hauteur = couverture["largeur"], couverture["hauteur"]
    zones = []
    for b in prediction.get("detection", {}).get("boites", []):
        x0, y0, x1, y1 = b["x0"] / largeur, b["y0"] / hauteur, b["x1"] / largeur, b["y1"] / hauteur
        zones.append(
            {
                "field": ZONES[b["classe"]],
                "page": 1,
                "zone": [round(v, 5) for v in (x0, y0, x1 - x0, y1 - y0)],
                "origin": b.get("ancrage", "position"),
            }
        )
    return zones


def vide(statut: str, code: str | None, message: str | None, versions: dict[str, Any]) -> dict[str, Any]:
    return {
        "contract_version": CONTRACT_VERSION,
        "status": statut,
        "error_code": code,
        "error_message": message,
        "model_versions": versions,
        "memory": None,
        "extraction": {"classification_scores": {}, "zones": [], "fields_raw": {}, "fields_normalized": {}},
        "confidence": None,
        "review_reasons": [],
        "document": {"support": None, "page_count": None, "page_rotation": 0, "image_quality": None, "text_source": None},
        "timings": {"total_seconds": 0.0, "cpu_seconds": {}},
    }


def construire(
    resultat: dict[str, Any], versions: dict[str, Any], document: dict[str, Any], filiere: dict[str, Any] | None
) -> dict[str, Any]:
    """Résultat d'un document lu jusqu'au bout, reconnu ou non comme mémoire."""
    prediction, extraction = resultat["prediction"], resultat["extraction"]
    c = prediction["classification"]
    scores = {
        "label": "memory" if c["label_predit"] == "memoire" else "other",
        "score": c["score_fusion"],
        "threshold": c["seuil"],
        "image_score": c.get("score_cnn"),
        "text_score": c.get("score_texte"),
        "modalities": [{"image": "image", "texte": "text"}[m] for m in c["modalites"]],
    }
    if extraction is None:
        sortie = vide(NOT_RECOGNIZED, "not_a_memory", "Le document n’a pas été reconnu comme un mémoire.", versions)
        sortie["extraction"]["classification_scores"] = scores
        sortie["document"] = document
        return sortie
    champs = extraction["champs"]
    memoire: dict[str, Any] = {
        "theme": propre(champs["theme"]["valeur"]) or None,
        "abstract": propre(champs["resume"]["valeur"]) or None,
        "year": _annee(champs["annee"]["valeur"]),
        "authors": _personnes(champs["auteurs"]["valeur"], champs["auteurs"]["brut"]),
        "supervisors": _personnes(champs["encadrants"]["valeur"], champs["encadrants"]["brut"]),
        "program_code": filiere["code"] if filiere else None,
    }
    zones = _zones(prediction, resultat["couverture"])
    origines = {z["field"]: z["origin"] for z in zones}
    support = "native" if extraction["source"] == "natif" else "scan"
    normalises: dict[str, Any] = {}
    motifs: list[dict[str, Any]] = [
        {"field": None, "code": m["code"], "message": m["message"]} for m in resultat["motifs"] if m["champ"] == "classification"
    ]
    for nom, source in CHAMPS.items():
        valeur, lecture = memoire[nom], champs[source]["confiance"]
        alertes = signaux(nom, valeur)
        confiance = fiabilite(nom, valeur, support, lecture, origines.get(nom), alertes)
        etat_champ = etat(valeur, confiance)
        messages = [a["message"] for a in alertes]
        if etat_champ == "vide":
            motifs.append({"field": nom, "code": "missing", "message": "Champ non trouvé dans le document."})
        elif alertes:
            motifs += [{"field": nom, **a} for a in alertes]
        elif etat_champ == "incertain":
            messages = ["Lecture peu sûre : à comparer avec la page de garde."]
            motifs.append({"field": nom, "code": "low_confidence", "message": messages[0]})
        normalises[nom] = {
            "value": [p["full_name"] for p in valeur] if isinstance(valeur, list) else valeur,
            "confidence": confiance,
            "reading_confidence": None if lecture is None else round(float(lecture), 4),
            "state": etat_champ,
            "message": " ".join(messages) or None,
        }
    normalises["program_code"] = {
        "value": memoire["program_code"],
        "confidence": None,
        "reading_confidence": None,
        "state": "incertain" if filiere else "vide",
        "message": "Filière déduite du texte de la page de garde : à confirmer." if filiere else None,
    }
    if filiere:
        motifs.append({"field": "program_code", "code": "inferred", "message": normalises["program_code"]["message"]})
    if document["image_quality"]:
        motifs += [
            {"field": None, "code": f"image_{m['criterion']}", "message": f"{m['message']} {m['advice']}"}
            for m in document["image_quality"]["reasons"]
        ]
    if versions["fallback_used"]:
        motifs.append({"field": None, "code": "fallback_version", "message": "Document lu par la version de secours."})
    page = [normalises[n]["confidence"] or 0.0 for n in ("theme", "authors", "supervisors", "year")]
    sortie = vide(SUCCEEDED, None, None, versions)
    sortie["memory"] = memoire
    sortie["extraction"] = {
        "classification_scores": scores,
        "zones": zones,
        "fields_raw": {
            **{nom: propre(champs[source]["brut"]) or None for nom, source in CHAMPS.items()},
            "program_code": filiere["source_text"] if filiere else None,
        },
        "fields_normalized": normalises,
    }
    sortie["confidence"] = round(sum(page) / len(page), 4)
    sortie["review_reasons"] = motifs
    sortie["document"] = document
    return sortie
