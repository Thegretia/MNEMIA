"""Accès aux données du catalogue : mémoires, filières, auteurs et encadrants.

Ces fonctions ne connaissent ni HTTP ni les droits. Elles font des ``flush`` mais jamais de
``commit`` : la transaction, le journal et les contrôles d'accès appartiennent au service appelant.
"""

from backend.db.repositories.memories import (
    create_memory,
    get_memory,
    list_memories,
    missing_fields,
    participant_names,
    set_participants,
    update_memory,
)
from backend.db.repositories.people import ParticipantInput, get_or_create_person
from backend.db.repositories.programs import get_program_by_code

__all__ = [
    "ParticipantInput",
    "create_memory",
    "get_memory",
    "get_or_create_person",
    "get_program_by_code",
    "list_memories",
    "missing_fields",
    "participant_names",
    "set_participants",
    "update_memory",
]
