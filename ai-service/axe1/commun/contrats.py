"""Schémas JSON du contrat de données de l'axe 1 et validation.

Les cinq interfaces stables sont documents.json, annotations.json,
predictions.json, extraction.json et catalogue.csv. Toute évolution
incompatible incrémente ``VERSION_CONTRAT``.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import jsonschema

from commun.contrat_service import SCHEMA_RESULTAT

VERSION_CONTRAT = "1.0"
CLASSES_ZONES = ["THEME", "AUTEURS", "ENCADRANTS", "ANNEE"]
LABELS = ["memoire", "autre"]
# Correspondance unique label <-> cible des modèles de classification (tâche J2 de TCHAKOENG) :
# chaque modèle rend P(memoire), donc memoire = 1 et autre = 0, quel que soit l'ordre de LABELS.
LABEL_POSITIF = "memoire"
INDICE_LABEL = {"autre": 0, "memoire": 1}


def cible_label(label: str) -> int:
    """Cible binaire d'un label du contrat ; refuse tout autre label (« incertain », casse différente...)."""
    if label not in INDICE_LABEL:
        raise ValueError(f"label hors contrat : {label!r} (attendu : {sorted(INDICE_LABEL)})")
    return INDICE_LABEL[label]


def label_predit(score: float, seuil: float) -> str:
    """Décision du contrat predictions.json : memoire si le score atteint le seuil."""
    return LABEL_POSITIF if score >= seuil else "autre"


COLONNES_CATALOGUE = [
    "doc_id",
    "filename",
    "theme",
    "auteurs",
    "encadrants",
    "annee",
    "resume",
    "type_pdf",
    "source_extraction",
]
SEPARATEUR_PERSONNES = " ; "

_DOC_ID = {"type": "string", "pattern": "^MNM-[0-9]{6}$"}
_BOITE = {
    "type": "object",
    "required": ["classe", "x0", "y0", "x1", "y1"],
    "properties": {
        "classe": {"enum": CLASSES_ZONES},
        "x0": {"type": "number", "minimum": 0},
        "y0": {"type": "number", "minimum": 0},
        "x1": {"type": "number", "minimum": 0},
        "y1": {"type": "number", "minimum": 0},
        "confiance": {"type": "number", "minimum": 0, "maximum": 1},
    },
}
_CHAMPS_VERITE = {
    "type": "object",
    "required": ["theme", "auteurs", "encadrants", "annee", "resume"],
    "properties": {
        "theme": {"type": "string"},
        "auteurs": {"type": "array", "items": {"type": "string"}},
        "encadrants": {"type": "array", "items": {"type": "string"}},
        "annee": {"type": "string"},
        "resume": {"type": "string"},
    },
}

SCHEMAS: dict[str, dict[str, Any]] = {
    "documents": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "documents.json",
        "type": "object",
        "required": ["version_contrat", "corpus", "synthetique", "documents"],
        "properties": {
            "version_contrat": {"const": VERSION_CONTRAT},
            "corpus": {"type": "string"},
            "synthetique": {"const": True},
            "documents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": [
                        "doc_id",
                        "fichier",
                        "sha256",
                        "type_pdf",
                        "label",
                        "sous_type",
                        "annee",
                        "nb_pages",
                        "pages",
                        "provenance",
                    ],
                    "properties": {
                        "doc_id": _DOC_ID,
                        "fichier": {"type": "string"},
                        "sha256": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "type_pdf": {"enum": ["numerique", "scan"]},
                        "label": {"enum": LABELS},
                        "sous_type": {"type": "string"},
                        "annee": {"type": "integer"},
                        "nb_pages": {"type": "integer", "minimum": 1},
                        "groupe": {"type": "string"},
                        "pages": {
                            "type": "array",
                            "items": {
                                "type": "object",
                                "required": ["page", "image", "largeur", "hauteur", "sha256"],
                                "properties": {
                                    "page": {"type": "integer", "minimum": 1},
                                    "image": {"type": "string"},
                                    "largeur": {"type": "integer"},
                                    "hauteur": {"type": "integer"},
                                    "sha256": {"type": "string"},
                                },
                            },
                        },
                        "provenance": {"type": "string"},
                    },
                },
            },
        },
    },
    "annotations": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "annotations.json",
        "type": "object",
        "required": ["version_contrat", "classes", "repere", "annotations"],
        "properties": {
            "version_contrat": {"const": VERSION_CONTRAT},
            "classes": {"const": CLASSES_ZONES},
            "repere": {"type": "string"},
            "annotations": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["doc_id", "label", "page", "largeur", "hauteur", "boites", "champs"],
                    "properties": {
                        "doc_id": _DOC_ID,
                        "label": {"enum": LABELS},
                        "page": {"type": "integer", "minimum": 1},
                        "largeur": {"type": "integer"},
                        "hauteur": {"type": "integer"},
                        "boites": {"type": "array", "items": _BOITE},
                        "champs": _CHAMPS_VERITE,
                        "page_resume": {"type": ["integer", "null"]},
                    },
                },
            },
        },
    },
    "predictions": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "predictions.json",
        "type": "object",
        "required": ["version_contrat", "modeles", "documents"],
        "properties": {
            "version_contrat": {"const": VERSION_CONTRAT},
            "modeles": {"type": "object"},
            "jeu": {"type": "string"},
            "documents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["doc_id"],
                    "properties": {
                        "doc_id": _DOC_ID,
                        "classification": {
                            "type": "object",
                            "required": ["score_fusion", "label_predit", "seuil", "modalites"],
                            "properties": {
                                "score_cnn": {"type": ["number", "null"]},
                                "score_texte": {"type": ["number", "null"]},
                                "score_fusion": {"type": "number", "minimum": 0, "maximum": 1},
                                "seuil": {"type": "number"},
                                "label_predit": {"enum": LABELS},
                                "modalites": {
                                    "type": "array",
                                    "items": {"enum": ["image", "texte"]},
                                },
                            },
                        },
                        "detection": {
                            "type": "object",
                            "required": ["page", "methode", "boites"],
                            "properties": {
                                "page": {"type": "integer"},
                                "methode": {"type": "string"},
                                "boites": {"type": "array", "items": _BOITE},
                            },
                        },
                    },
                },
            },
        },
    },
    "extraction": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "extraction.json",
        "type": "object",
        "required": ["version_contrat", "documents"],
        "properties": {
            "version_contrat": {"const": VERSION_CONTRAT},
            "configuration": {"type": "object"},
            "documents": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["doc_id", "source", "champs", "temps_cpu_s", "nb_pages"],
                    "properties": {
                        "doc_id": _DOC_ID,
                        "source": {"enum": ["natif", "ocr_tesseract", "ocr_easyocr"]},
                        "nb_pages": {"type": "integer"},
                        "temps_cpu_s": {"type": "number"},
                        "champs": {
                            "type": "object",
                            "required": ["theme", "auteurs", "encadrants", "annee", "resume"],
                            "additionalProperties": {
                                "type": "object",
                                "required": ["valeur", "brut"],
                                "properties": {
                                    "valeur": {"type": ["string", "array"]},
                                    "brut": {"type": "string"},
                                    "confiance": {"type": ["number", "null"]},
                                },
                            },
                        },
                    },
                },
            },
        },
    },
    "transcriptions": {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "title": "transcriptions.json",
        "description": "Textes de référence par document, reliés au doc_id ; corpus synthétique uniquement.",
        "type": "object",
        "required": ["version_contrat", "corpus", "synthetique", "generateur", "transcriptions"],
        "properties": {
            "version_contrat": {"const": VERSION_CONTRAT},
            "corpus": {"type": "string"},
            "synthetique": {"const": True},
            "generateur": {
                "type": "object",
                "required": ["nom", "graine"],
                "properties": {"nom": {"type": "string"}, "graine": {"type": "integer"}},
            },
            "transcriptions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": ["doc_id", "label", "source", "langue", "champs", "pages", "sha256_texte"],
                    "additionalProperties": False,
                    "properties": {
                        "doc_id": _DOC_ID,
                        "label": {"enum": LABELS},
                        "source": {"enum": ["synthetique", "manuelle", "ocr"]},
                        "langue": {"const": "fr"},
                        "champs": _CHAMPS_VERITE,
                        "pages": {
                            "type": "array",
                            "minItems": 1,
                            "items": {
                                "type": "object",
                                "required": ["page", "texte"],
                                "additionalProperties": False,
                                "properties": {
                                    "page": {"type": "integer", "minimum": 1},
                                    "texte": {"type": "string", "minLength": 1},
                                },
                            },
                        },
                        "sha256_texte": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                    },
                },
            },
        },
    },
}


SCHEMAS["resultat_service"] = SCHEMA_RESULTAT


class ErreurContrat(ValueError):
    """Levée quand un fichier ne respecte pas le contrat de données."""


def valider(donnees: Any, schema: str) -> None:
    try:
        jsonschema.validate(donnees, SCHEMAS[schema])
    except jsonschema.ValidationError as erreur:
        raise ErreurContrat(f"{schema}.json non conforme : {erreur.message}") from erreur


def exporter_schemas(dossier: Path) -> list[Path]:
    """Écrit un fichier ``<nom>.schema.json`` par schéma et le contrat CSV."""
    dossier.mkdir(parents=True, exist_ok=True)
    ecrits = []
    for nom, schema in SCHEMAS.items():
        chemin = dossier / f"{nom}.schema.json"
        chemin.write_text(json.dumps(schema, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        ecrits.append(chemin)
    csv_contrat = {
        "fichier": "catalogue.csv",
        "encodage": "UTF-8",
        "separateur": ",",
        "guillemets": "RFC 4180",
        "colonnes": COLONNES_CATALOGUE,
        "separateur_personnes": SEPARATEUR_PERSONNES,
        "regle": "une ligne par doc_id ; filename = nom du fichier traité, extension comprise, sans le dossier ; champ inconnu laissé vide",
    }
    chemin = dossier / "catalogue.contrat.json"
    chemin.write_text(json.dumps(csv_contrat, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    ecrits.append(chemin)
    return ecrits
