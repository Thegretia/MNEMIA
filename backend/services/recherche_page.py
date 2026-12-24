"""Match a temporary cover OCR result against accessible catalogue metadata."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.catalog import Memory, MemoryParticipant
from backend.db.models.ingestion import DocumentSource
from backend.db.models.identity import User
from backend.domain.enums import (
    DocumentKind,
    DocumentStatus,
    ParticipantType,
    PublicationStatus,
    ReviewStatus,
)
from backend.services.memory_access import check_access
from backend.services.search.visibility import local_today

SEUIL = 0.34
MAX_RESULTATS = 5


def mots(texte: str) -> set[str]:
    decompose = unicodedata.normalize("NFKD", texte.lower())
    propre = "".join(c for c in decompose if not unicodedata.combining(c))
    return {mot for mot in re.findall(r"[a-z0-9]+", propre) if len(mot) > 3}


def _ratio(known: set[str], observed: set[str]) -> float:
    return len(known & observed) / len(known) if known else 0.0


def _participants(memory: Memory, kind: ParticipantType) -> list[str]:
    return [
        link.person.full_name
        for link in memory.participants
        if link.participant_type == kind
    ]


def chercher(
    fiche: dict,
    session: Session,
    user: User,
    today: date | None = None,
) -> list[dict]:
    """Rank published memories by cover theme, participant names and exact year.

    Axe 1 currently supplies cover extraction for catalogue ingestion, not BF09's
    query-to-catalogue matcher. This route OCRs the submitted page with Tesseract
    and compares it with the stored Axe 1 fields, without storing the query file.
    """
    page_text = fiche.get("texte") or ""
    observed = mots(page_text)
    page_year = fiche.get("annee")
    today = today or local_today()
    query = (
        select(Memory)
        .where(
            Memory.publication_status == PublicationStatus.PUBLISHED,
            Memory.review_status == ReviewStatus.APPROVED,
        )
        .options(selectinload(Memory.participants).joinedload(MemoryParticipant.person))
    )

    ranked: list[tuple[float, Memory, list[str]]] = []
    for memory in session.scalars(query):
        if not check_access(user, memory, today).allowed:
            continue
        theme_terms = mots(memory.theme or "")
        authors = _participants(memory, ParticipantType.AUTHOR)
        supervisors = _participants(memory, ParticipantType.SUPERVISOR)
        participant_terms = mots(" ".join([*authors, *supervisors]))
        theme_score = _ratio(theme_terms, observed)
        participant_score = _ratio(participant_terms, observed)
        year_score = float(page_year is not None and memory.year == page_year)
        if theme_terms and participant_terms:
            score = 0.70 * theme_score + 0.25 * participant_score + 0.05 * year_score
        elif theme_terms:
            score = 0.90 * theme_score + 0.10 * year_score
        elif participant_terms:
            score = 0.90 * participant_score + 0.10 * year_score
        else:
            continue
        if score < SEUIL:
            continue
        matched = []
        if theme_score:
            matched.append("theme")
        if participant_score:
            if any(mots(name) & observed for name in authors):
                matched.append("auteur")
            if any(mots(name) & observed for name in supervisors):
                matched.append("encadrant")
        if year_score:
            matched.append("annee")
        ranked.append((score, memory, matched))

    ranked.sort(key=lambda row: (-row[0], -(row[1].year or 0), str(row[1].id)))
    selected = ranked[:MAX_RESULTATS]
    memory_ids = [memory.id for _, memory, _ in selected]
    pdf_names: dict = {}
    if memory_ids:
        documents = session.execute(
            select(DocumentSource.memory_id, DocumentSource.original_filename)
            .where(
                DocumentSource.memory_id.in_(memory_ids),
                DocumentSource.kind == DocumentKind.MEMORY_PDF,
                DocumentSource.status.in_([DocumentStatus.RECEIVED, DocumentStatus.READY]),
            )
            .order_by(DocumentSource.created_at.desc(), DocumentSource.id.desc())
        ).all()
        for memory_id, filename in documents:
            pdf_names.setdefault(memory_id, filename)

    return [
        {
            "id": str(memory.id),
            "theme": memory.theme,
            "annee": memory.year,
            "score": round(score, 3),
            "champs_correspondants": matched,
            "pdf_filename": pdf_names.get(memory.id),
            "pdf_url": f"/api/v1/memoires/{memory.id}/pdf" if memory.id in pdf_names else None,
        }
        for score, memory, matched in selected
    ]
