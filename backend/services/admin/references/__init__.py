"""Gestion des listes de référence (BF27) : filières, années et enseignants.

Une entrée déjà utilisée par des mémoires n’est jamais supprimée : on la désactive, ce qui la
retire des listes proposées sans casser les fiches existantes.
"""

from backend.services.admin.references.programs import (
    create_program,
    delete_program,
    get_program,
    list_programs,
    update_program,
)
from backend.services.admin.references.teachers import (
    create_teacher,
    delete_teacher,
    get_teacher,
    list_teachers,
    serialize_public_teachers,
    serialize_teachers,
    update_teacher,
)
from backend.services.admin.references.years import (
    create_year,
    delete_year,
    get_year,
    list_years,
    update_year,
)

__all__ = [
    "create_program",
    "create_teacher",
    "create_year",
    "delete_program",
    "delete_teacher",
    "delete_year",
    "get_program",
    "get_teacher",
    "get_year",
    "list_programs",
    "list_teachers",
    "list_years",
    "serialize_public_teachers",
    "serialize_teachers",
    "update_program",
    "update_teacher",
    "update_year",
]
