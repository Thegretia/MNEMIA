"""Schéma JSON du résultat rendu au backend par ``mnemia_axe1`` (``contrats/resultat_service.schema.json``).

Les noms suivent les modèles du backend ; ``docs/integration_backend.md`` donne la correspondance colonne par colonne."""

from __future__ import annotations

from typing import Any

_TEXTE = {"type": ["string", "null"]}
_CONFIANCE = {"type": ["number", "null"], "minimum": 0, "maximum": 1}
CHAMPS_FICHE = ["theme", "abstract", "year", "authors", "supervisors", "program_code"]


def _objet(proprietes: dict[str, Any], **plus: Any) -> dict[str, Any]:
    return {"type": "object", "required": list(proprietes), "additionalProperties": False, "properties": proprietes, **plus}


_PERSONNES = {
    "type": "array",
    "items": _objet({"full_name": {"type": "string", "minLength": 1, "maxLength": 180}, "source_text": _TEXTE}),
}
_ANNEE = {"type": ["integer", "null"], "minimum": 1900, "maximum": 2100}
_MEMOIRE = _objet(
    {"theme": _TEXTE, "abstract": _TEXTE, "year": _ANNEE, "authors": _PERSONNES, "supervisors": _PERSONNES, "program_code": _TEXTE},
)
_CHAMP = _objet(
    {
        "value": {"type": ["string", "integer", "array", "null"]},
        "confidence": _CONFIANCE,
        "reading_confidence": _CONFIANCE,
        "state": {"enum": ["detecte", "incertain", "vide"]},
        "message": _TEXTE,
    }
)
_ZONE = _objet(
    {
        "field": {"enum": ["theme", "authors", "supervisors", "year"]},
        "page": {"const": 1},
        "zone": {"type": "array", "minItems": 4, "maxItems": 4, "items": {"type": "number", "minimum": 0, "maximum": 1}},
        "origin": {"type": "string"},
    }
)
SCHEMA_RESULTAT: dict[str, Any] = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "title": "resultat_service",
    **_objet(
        {
            "contract_version": {"const": "1.0"},
            "status": {"enum": ["succeeded", "not_recognized", "failed"]},
            "error_code": {"type": ["string", "null"], "maxLength": 80},
            "error_message": _TEXTE,
            "model_versions": {"type": "object", "required": ["pipeline", "fallback_used", "detection", "ocr"]},
            "memory": {"anyOf": [{"type": "null"}, _MEMOIRE]},
            "extraction": _objet(
                {
                    "classification_scores": {"type": "object"},
                    "zones": {"type": "array", "items": _ZONE},
                    "fields_raw": {"type": "object", "additionalProperties": _TEXTE},
                    "fields_normalized": {"type": "object", "propertyNames": {"enum": CHAMPS_FICHE}, "additionalProperties": _CHAMP},
                }
            ),
            "confidence": _CONFIANCE,
            "review_reasons": {
                "type": "array",
                "items": _objet({"field": {"enum": [*CHAMPS_FICHE, None]}, "code": {"type": "string"}, "message": {"type": "string"}}),
            },
            "document": _objet(
                {
                    "support": {"enum": ["digital_pdf", "scanned_pdf", "photo", None]},
                    "page_count": {"type": ["integer", "null"]},
                    "page_rotation": {"enum": [0, 90, 180, 270]},
                    "image_quality": {"type": ["object", "null"]},
                    "text_source": {"enum": ["native_text", "ocr", None]},
                }
            ),
            "timings": _objet({"total_seconds": {"type": "number"}, "cpu_seconds": {"type": "object"}}),
        }
    ),
    "allOf": [
        {
            "if": {"properties": {"status": {"const": "succeeded"}}},
            "then": {"properties": {"memory": {"type": "object"}, "error_code": {"type": "null"}}},
        },
        {
            "if": {"properties": {"status": {"enum": ["not_recognized", "failed"]}}},
            "then": {"properties": {"memory": {"type": "null"}, "error_code": {"type": "string"}}},
        },
    ],
}
