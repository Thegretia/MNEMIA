from __future__ import annotations

from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, selectinload

from backend.api.dependencies import CurrentUser
from backend.core.config import Settings, get_settings
from backend.db.models.catalog import IndexedPassage, Memory, MemoryParticipant, Person, Program
from backend.db.models.ingestion import DocumentSource
from backend.db.session import get_db
from backend.domain.enums import (
    AccessLevel,
    DocumentKind,
    DocumentStatus,
    ParticipantType,
    PublicationStatus,
)
from backend.schemas.catalog import MemoryDetail, MemorySearchResponse, MemorySummary, PageSearchResponse
from backend.services.page_search import (
    OcrUnavailableError,
    PageUnreadableError,
    extract_page_text,
    rank_passages,
    search_tokens,
)


router = APIRouter(tags=["Catalogue"])


def _visible_memory_conditions(today: date):
    return (
        Memory.publication_status == PublicationStatus.PUBLISHED,
        or_(
            Memory.access_level == AccessLevel.NORMAL,
            and_(Memory.access_level == AccessLevel.EMBARGOED, Memory.embargo_until <= today),
        ),
    )


def _memory_options():
    return (
        selectinload(Memory.program),
        selectinload(Memory.participants).selectinload(MemoryParticipant.person),
    )


def _summary(memory: Memory) -> MemorySummary:
    authors = [
        participant.person.full_name
        for participant in memory.participants
        if participant.participant_type == ParticipantType.AUTHOR
    ]
    return MemorySummary(
        id=memory.id,
        titre=memory.theme,
        auteurs=authors,
        annee=memory.year,
        filiere=memory.program.name if memory.program else None,
    )


def _ready_pdf(session: Session, memory_id: UUID) -> DocumentSource | None:
    return session.scalar(
        select(DocumentSource)
        .where(
            DocumentSource.memory_id == memory_id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
            DocumentSource.status == DocumentStatus.READY,
            DocumentSource.is_temporary.is_(False),
        )
        .order_by(DocumentSource.created_at.desc())
    )


@router.get("/memoires", response_model=MemorySearchResponse, summary="Rechercher des mémoires publiés")
def search_memories(
    _: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    recherche: Annotated[str, Query(min_length=2, max_length=160)],
) -> MemorySearchResponse:
    term = recherche.strip()
    if len(term) < 2:
        return MemorySearchResponse(memoires=[])
    escaped_term = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped_term}%"
    participant_matches = select(MemoryParticipant.memory_id).join(Person).where(
        Person.full_name.ilike(pattern, escape="\\")
    )
    memories = session.scalars(
        select(Memory)
        .outerjoin(Program)
        .where(
            *_visible_memory_conditions(date.today()),
            or_(
                Memory.theme.ilike(pattern, escape="\\"),
                Memory.abstract.ilike(pattern, escape="\\"),
                Program.name.ilike(pattern, escape="\\"),
                Memory.id.in_(participant_matches),
            ),
        )
        .options(*_memory_options())
        .order_by(Memory.year.desc().nullslast(), Memory.theme)
        .limit(30)
    ).all()
    return MemorySearchResponse(memoires=[_summary(memory) for memory in memories])


@router.get("/memoires/{memory_id}", response_model=MemoryDetail, summary="Consulter une fiche publiée")
def get_memory(
    memory_id: UUID,
    _: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
) -> MemoryDetail:
    memory = session.scalar(
        select(Memory)
        .where(Memory.id == memory_id, *_visible_memory_conditions(date.today()))
        .options(*_memory_options())
    )
    if memory is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": "MEMOIRE_INTROUVABLE", "message": "Mémoire introuvable."},
        )

    pdf = _ready_pdf(session, memory.id)
    summary = _summary(memory)
    return MemoryDetail(
        **summary.model_dump(),
        theme=memory.theme,
        encadrants=[
            participant.person.full_name
            for participant in memory.participants
            if participant.participant_type == ParticipantType.SUPERVISOR
        ],
        resume=memory.abstract,
        acces_pdf=pdf is not None,
        confidentiel=memory.access_level == AccessLevel.CONFIDENTIAL,
        sous_embargo=(
            memory.access_level == AccessLevel.EMBARGOED
            and memory.embargo_until is not None
            and memory.embargo_until > date.today()
        ),
    )


@router.get("/memoires/{memory_id}/pdf", summary="Lire le PDF autorisé d’un mémoire")
def get_memory_pdf(
    memory_id: UUID,
    _: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    memory = session.scalar(
        select(Memory).where(Memory.id == memory_id, *_visible_memory_conditions(date.today()))
    )
    if memory is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Mémoire introuvable.")
    document = _ready_pdf(session, memory_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Lecture du PDF non autorisée.")

    root = settings.storage_root.resolve()
    path = (root / document.storage_key).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Fichier PDF indisponible.")
    return FileResponse(
        path,
        media_type="application/pdf",
        filename="memoire.pdf",
        content_disposition_type="inline",
        headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"},
    )


@router.post("/recherche-par-page", response_model=PageSearchResponse, summary="Retrouver un mémoire à partir d’une page")
def search_by_page(
    _: CurrentUser,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    page: Annotated[UploadFile, File(description="Une page au format JPG, PNG, WebP ou PDF")],
) -> PageSearchResponse:
    payload = page.file.read(settings.max_upload_bytes + 1)
    if len(payload) > settings.max_upload_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail={"code": "FICHIER_TROP_VOLUMINEUX", "message": "Le fichier dépasse la limite de 50 Mio."},
        )
    try:
        page_text = extract_page_text(payload)
    except ValueError as exc:
        message = (
            "Le PDF doit contenir exactement une page."
            if str(exc) == "one_page_pdf_required"
            else "Format de page non pris en charge."
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "FICHIER_INVALIDE", "message": message},
        ) from exc
    except OcrUnavailableError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "OCR_INDISPONIBLE", "message": "Le service de lecture de page est momentanément indisponible."},
        ) from exc

    query_terms = set(search_tokens(page_text))
    if len(query_terms) < 4:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "PAGE_ILLISIBLE", "message": "La page ne contient pas assez de texte lisible."},
        )
    search_terms = sorted((term for term in query_terms if len(term) >= 4), key=len, reverse=True)[:12]
    if not search_terms:
        return PageSearchResponse(statut="aucun_resultat", meilleur_resultat=None, travaux_proches=[])

    passage_filter = or_(*(IndexedPassage.content.ilike(f"%{term}%") for term in search_terms))
    passages = session.execute(
        select(IndexedPassage.memory_id, IndexedPassage.content)
        .join(Memory, IndexedPassage.memory_id == Memory.id)
        .where(*_visible_memory_conditions(date.today()), passage_filter)
        .limit(1000)
    ).all()
    try:
        hits = rank_passages(page_text, [(memory_id, content) for memory_id, content in passages])
    except PageUnreadableError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "PAGE_ILLISIBLE", "message": "La page ne contient pas assez de texte lisible."},
        ) from exc
    if not hits:
        return PageSearchResponse(statut="aucun_resultat", meilleur_resultat=None, travaux_proches=[])

    hit_ids = [hit.memory_id for hit in hits[:6]]
    hit_memories = session.scalars(
        select(Memory)
        .where(Memory.id.in_(hit_ids), *_visible_memory_conditions(date.today()))
        .options(*_memory_options())
    ).all()
    by_id = {memory.id: memory for memory in hit_memories}
    ordered = [by_id[memory_id] for memory_id in hit_ids if memory_id in by_id]
    if not ordered:
        return PageSearchResponse(statut="aucun_resultat", meilleur_resultat=None, travaux_proches=[])
    return PageSearchResponse(
        statut="ok",
        meilleur_resultat=_summary(ordered[0]),
        travaux_proches=[_summary(memory) for memory in ordered[1:4]],
    )
