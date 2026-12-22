"""Lecture et écriture JSON en UTF-8, avec validation optionnelle contre un schéma du contrat."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from commun.contrats import valider


def ecrire_json(chemin: Path, donnees: Any, schema: str | None = None) -> None:
    if schema is not None:
        valider(donnees, schema)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    chemin.write_text(json.dumps(donnees, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def lire_json(chemin: Path, schema: str | None = None) -> Any:
    donnees = json.loads(chemin.read_text(encoding="utf-8"))
    if schema is not None:
        valider(donnees, schema)
    return donnees
