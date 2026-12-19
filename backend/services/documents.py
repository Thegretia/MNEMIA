"""Cas d'usage du stockage privé : dépôt, lecture contrôlée, remplacement et références.

Règles appliquées :
- tout accès à un fichier passe par une décision d'autorisation côté serveur ;
- la base garde la référence (storage_key), la taille et le SHA-256 ; le fichier
  est vérifié avant d'être servi ;
- un remplacement ne détruit jamais l'ancien fichier : il est archivé et chaîné ;
- l'archivage est logique et réversible par un administrateur (RG07) ;
- les refus d'accès, remplacements, archivages et anomalies d'intégrité sont journalisés.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import BinaryIO
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.orm import Session

from backend.core.config import Settings
from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource
from backend.domain.enums import AccessLevel, DocumentKind, DocumentStatus, PublicationStatus
from backend.domain.file_types import HEAD_BYTES, TAIL_BYTES, FileRejected, inspect_upload
from backend.services.audit import record_audit
from backend.services.memory_access import check_access, is_staff
from backend.storage import ObjectTooLarge, PrivateStorage


# Un document « vivant » peut être servi ; archivé ou rejeté, il ne l'est plus.
ACTIVE_STATUSES = (DocumentStatus.RECEIVED, DocumentStatus.READY)


class DocumentServiceError(Exception):
    """Erreur métier convertie en réponse HTTP par l'API (code stable + message clair)."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


@dataclass(frozen=True)
class RequestContext:
    actor: User
    request_id: str | None = None


# --------------------------------------------------------------------------- lecture
def current_memory_pdf(
    session: Session, memory_id: UUID, *, ready_only: bool = False
) -> DocumentSource | None:
    """Le PDF servi pour un mémoire : la version active la plus récente.

    ``ready_only`` : seuls les PDF prêts (statut ``ready``), comme ``pdf_url`` de la recherche.
    """
    statuses = (DocumentStatus.READY,) if ready_only else ACTIVE_STATUSES
    return session.scalar(
        select(DocumentSource)
        .where(
            DocumentSource.memory_id == memory_id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
            DocumentSource.status.in_(statuses),
            DocumentSource.is_temporary.is_(False),
        )
        .order_by(DocumentSource.version.desc(), DocumentSource.created_at.desc())
        .limit(1)
    )


def list_memory_documents(session: Session, memory_id: UUID) -> list[DocumentSource]:
    _get_memory(session, memory_id)
    return list(
        session.scalars(
            select(DocumentSource)
            .where(DocumentSource.memory_id == memory_id)
            .order_by(DocumentSource.kind, DocumentSource.version.desc(), DocumentSource.created_at.desc())
        ).all()
    )


def get_document(session: Session, document_id: UUID, *, for_update: bool = False) -> DocumentSource:
    if for_update:
        # Verrou de ligne (PostgreSQL) relu depuis la base : la décision prise ensuite
        # (rattachement, restauration) reste valable jusqu'au commit.
        document = session.scalar(
            select(DocumentSource)
            .where(DocumentSource.id == document_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
    else:
        document = session.get(DocumentSource, document_id)
    if document is None:
        raise DocumentServiceError(404, "document_not_found", "Document introuvable.")
    return document


def _get_memory(session: Session, memory_id: UUID, *, for_update: bool = False) -> Memory:
    statement = select(Memory).where(Memory.id == memory_id)
    if for_update:
        statement = statement.with_for_update().execution_options(populate_existing=True)
    memory = session.scalar(statement)
    if memory is None:
        raise DocumentServiceError(404, "memory_not_found", "Mémoire introuvable.")
    return memory


def _deny(
    session: Session,
    ctx: RequestContext,
    *,
    memory_id: UUID,
    reason: str,
    status_code: int,
    code: str,
    message: str,
) -> DocumentServiceError:
    record_audit(
        session,
        actor_id=ctx.actor.id,
        action="document.read_denied",
        target_type="memory",
        target_id=memory_id,
        outcome="denied",
        details={"reason": reason},
        request_id=ctx.request_id,
    )
    session.commit()
    return DocumentServiceError(status_code, code, message)


def _record_restricted_read(
    session: Session, ctx: RequestContext, document: DocumentSource, memory: Memory
) -> None:
    """Lecture autorisée d'un document restreint ou non publié : on garde une trace."""
    if memory.access_level == AccessLevel.NORMAL and memory.publication_status == PublicationStatus.PUBLISHED:
        return
    record_audit(
        session,
        actor_id=ctx.actor.id,
        action="document.read_restricted",
        target_type="document",
        target_id=document.id,
        outcome="success",
        details={
            "memory_id": str(memory.id),
            "access_level": memory.access_level.value,
            "publication_status": memory.publication_status.value,
        },
        request_id=ctx.request_id,
    )
    session.commit()


def embargo_still_active(memory: Memory, today: date) -> bool:
    """Décision D3 : le jour de ``embargo_until``, le mémoire est encore sous embargo.

    Même borne que la recherche (``services/search/visibility.py`` : ``embargo_until < today``).
    """
    return memory.access_level == AccessLevel.EMBARGOED and (
        memory.embargo_until is None or memory.embargo_until >= today
    )


def authorize_memory_pdf(
    session: Session, ctx: RequestContext, memory_id: UUID, *, today: date
) -> DocumentSource:
    """Contrôle d'accès complet avant toute lecture du PDF d'un mémoire."""
    memory = session.get(Memory, memory_id)
    if memory is None:
        raise DocumentServiceError(404, "memory_not_found", "Mémoire introuvable.")

    # Règle d'accès unique du projet (services/memory_access.py), partagée avec la
    # recherche et le chatbot : publication, confidentialité et embargo.
    access = check_access(ctx.actor, memory, today)
    staff = is_staff(ctx.actor)
    # check_access ouvre la lecture dès le jour de fin d'embargo ; la recherche ne montre
    # le mémoire que le lendemain (D3). Le PDF suit la borne la plus restrictive.
    if not access.allowed or (not staff and embargo_still_active(memory, today)):
        if memory.publication_status != PublicationStatus.PUBLISHED:
            # Même réponse qu'un mémoire inexistant : on ne révèle pas une fiche non publiée.
            raise _deny(
                session, ctx, memory_id=memory_id, reason="not_published",
                status_code=404, code="memory_not_found", message="Mémoire introuvable.",
            )
        if memory.access_level == AccessLevel.EMBARGOED:
            until = memory.embargo_until.strftime("%d/%m/%Y") if memory.embargo_until else "nouvel ordre"
            raise _deny(
                session, ctx, memory_id=memory_id, reason="embargoed",
                status_code=403, code="access_embargoed",
                message=f"Accès refusé : ce mémoire est sous embargo jusqu’au {until}.",
            )
        raise _deny(
            session, ctx, memory_id=memory_id, reason="confidential",
            status_code=403, code="access_confidential",
            message="Accès refusé : ce mémoire est confidentiel.",
        )

    # Les étudiants et enseignants ne lisent qu'un PDF prêt ; le personnel voit aussi
    # un fichier en cours de traitement, pour la revue.
    document = current_memory_pdf(session, memory_id, ready_only=not staff)
    if document is None:
        raise DocumentServiceError(404, "pdf_not_available", "Aucun PDF disponible pour ce mémoire.")

    _record_restricted_read(session, ctx, document, memory)
    return document


def authorize_document_content(
    session: Session, ctx: RequestContext, document_id: UUID
) -> DocumentSource:
    """Lecture par le personnel (revue) : autorisée, mais tracée si le mémoire est restreint."""
    document = get_document(session, document_id)
    if document.memory_id is not None:
        memory = session.get(Memory, document.memory_id)
        if memory is not None:
            _record_restricted_read(session, ctx, document, memory)
    return document


def ensure_integrity(
    session: Session, storage: PrivateStorage, ctx: RequestContext, document: DocumentSource
) -> None:
    """Vérifier taille et SHA-256 avant de servir ; ne jamais servir un fichier altéré."""
    report = storage.verify(
        document.storage_key, expected_size=document.size_bytes, expected_sha256=document.sha256
    )
    if report.ok:
        return
    problem = "missing_file" if not report.exists else (
        "size_mismatch" if not report.size_ok else "hash_mismatch"
    )
    record_audit(
        session,
        actor_id=ctx.actor.id,
        action="document.integrity_failure",
        target_type="document",
        target_id=document.id,
        outcome="error",
        details={"problem": problem},
        request_id=ctx.request_id,
    )
    session.commit()
    if not report.exists:
        raise DocumentServiceError(
            404, "file_missing",
            "Le fichier référencé est introuvable dans le stockage privé ; l’administrateur a été signalé.",
        )
    raise DocumentServiceError(
        500, "integrity_error",
        "L’intégrité du fichier n’a pas pu être confirmée ; il ne sera pas servi.",
    )


# --------------------------------------------------------------------------- écriture
def _inspect(stream: BinaryIO, filename: str | None, kind: DocumentKind, settings: Settings):
    if not stream.seekable():
        raise DocumentServiceError(400, "stream_not_seekable", "Flux de fichier non lisible.")
    stream.seek(0, 2)
    size = stream.tell()
    stream.seek(0)
    head = stream.read(HEAD_BYTES)
    stream.seek(max(0, size - TAIL_BYTES))
    tail = stream.read(TAIL_BYTES)
    stream.seek(0)
    try:
        return inspect_upload(
            filename=filename, head=head, tail=tail, size_bytes=size,
            max_bytes=settings.max_upload_bytes, kind=kind,
        )
    except FileRejected as exc:
        status_code = 413 if exc.code == "file_too_large" else 422
        raise DocumentServiceError(status_code, exc.code, exc.message) from exc


def _store(
    session: Session,
    storage: PrivateStorage,
    settings: Settings,
    *,
    stream: BinaryIO,
    filename: str | None,
    kind: DocumentKind,
    actor: User,
) -> DocumentSource:
    inspected = _inspect(stream, filename, kind, settings)
    try:
        stored = storage.save(stream, max_bytes=settings.max_upload_bytes)
    except ObjectTooLarge as exc:
        raise DocumentServiceError(413, "file_too_large", str(exc)) from exc
    document = DocumentSource(
        uploaded_by_id=actor.id,
        original_filename=inspected.safe_filename,
        media_type=inspected.media_type,
        kind=kind,
        size_bytes=stored.size_bytes,
        sha256=stored.sha256,
        storage_key=stored.key,
        is_temporary=False,
    )
    session.add(document)
    return document


def _commit_outcome_unknown(exc: Exception) -> bool:
    """Connexion perdue pendant le commit : la base a peut-être validé la transaction."""
    return isinstance(exc, OperationalError) or (
        isinstance(exc, DBAPIError) and exc.connection_invalidated
    )


def _commit_or_discard(session: Session, storage: PrivateStorage, document: DocumentSource) -> None:
    """Valider la transaction ; si la base l'a refusée, supprimer le fichier devenu orphelin.

    Si l'issue du commit est inconnue (connexion coupée), le fichier est conservé : une
    référence validée ne doit jamais pointer vers un fichier supprimé. Un éventuel
    orphelin est signalé par ``GET /admin/storage/check``.
    """
    try:
        session.commit()
    except Exception as exc:
        session.rollback()
        if not _commit_outcome_unknown(exc):
            storage.delete(document.storage_key)
        raise


def _probable_duplicates(session: Session, document: DocumentSource) -> list[UUID]:
    return list(
        session.scalars(
            select(DocumentSource.id).where(
                DocumentSource.sha256 == document.sha256,
                DocumentSource.id != document.id,
                DocumentSource.is_temporary.is_(False),
            )
        ).all()
    )


def upload_document(
    session: Session,
    storage: PrivateStorage,
    settings: Settings,
    ctx: RequestContext,
    *,
    stream: BinaryIO,
    filename: str | None,
    kind: DocumentKind,
    memory_id: UUID | None = None,
) -> tuple[DocumentSource, list[UUID]]:
    """Déposer un fichier dans la zone privée et créer sa référence en base."""
    if kind == DocumentKind.SEARCH_PAGE:
        raise DocumentServiceError(
            422, "kind_not_allowed", "Les pages de recherche ne sont pas versées au stockage des mémoires."
        )
    if memory_id is not None:
        _get_memory(session, memory_id, for_update=True)
        if kind == DocumentKind.MEMORY_PDF and current_memory_pdf(session, memory_id) is not None:
            raise DocumentServiceError(
                409, "memory_already_has_pdf",
                "Ce mémoire possède déjà un PDF : utilisez le remplacement.",
            )

    document = _store(session, storage, settings, stream=stream, filename=filename, kind=kind, actor=ctx.actor)
    document.memory_id = memory_id
    if memory_id is not None:
        # Rattaché directement à une fiche par un agent habilité : prêt à être servi.
        # Sans fiche, le fichier attend le traitement de l'import (statut « received »).
        document.status = DocumentStatus.READY
    try:
        session.flush()
        duplicates = _probable_duplicates(session, document)
        record_audit(
            session,
            actor_id=ctx.actor.id,
            action="document.upload",
            target_type="document",
            target_id=document.id,
            outcome="success",
            details={
                "kind": kind.value,
                "memory_id": str(memory_id) if memory_id else None,
                "size_bytes": document.size_bytes,
                "sha256": document.sha256,
                "probable_duplicates": [str(d) for d in duplicates],
            },
            request_id=ctx.request_id,
        )
    except Exception:
        session.rollback()
        storage.delete(document.storage_key)
        raise
    _commit_or_discard(session, storage, document)
    return document, duplicates


def replace_memory_pdf(
    session: Session,
    storage: PrivateStorage,
    settings: Settings,
    ctx: RequestContext,
    *,
    memory_id: UUID,
    stream: BinaryIO,
    filename: str | None,
    reason: str | None,
) -> tuple[DocumentSource, DocumentSource | None]:
    """Remplacer (ou attacher) le PDF d'un mémoire en conservant la version précédente."""
    _get_memory(session, memory_id, for_update=True)
    previous = current_memory_pdf(session, memory_id)
    last_version = session.scalar(
        select(func.max(DocumentSource.version)).where(
            DocumentSource.memory_id == memory_id,
            DocumentSource.kind == DocumentKind.MEMORY_PDF,
        )
    ) or 0

    document = _store(
        session, storage, settings, stream=stream, filename=filename,
        kind=DocumentKind.MEMORY_PDF, actor=ctx.actor,
    )
    if previous is not None and previous.sha256 == document.sha256:
        session.expunge(document)
        storage.delete(document.storage_key)
        raise DocumentServiceError(
            409, "identical_file", "Le fichier déposé est identique au PDF actuel : rien à remplacer."
        )

    document.memory_id = memory_id
    document.status = DocumentStatus.READY  # déposé et vérifié par un agent habilité
    document.version = last_version + 1
    document.replaces_id = previous.id if previous else None
    previous_status = previous.status if previous else None
    if previous is not None:
        previous.status = DocumentStatus.ARCHIVED  # conservé, jamais supprimé
    try:
        session.flush()
        record_audit(
            session,
            actor_id=ctx.actor.id,
            action="document.replace" if previous else "document.attach",
            target_type="memory",
            target_id=memory_id,
            outcome="success",
            details={
                "new_document_id": str(document.id),
                "new_version": document.version,
                "previous_document_id": str(previous.id) if previous else None,
                "previous_version": previous.version if previous else None,
                "previous_status": previous_status.value if previous_status else None,
                "sha256": document.sha256,
                "reason": (reason or "")[:500] or None,
            },
            request_id=ctx.request_id,
        )
    except Exception:
        session.rollback()
        storage.delete(document.storage_key)
        raise
    _commit_or_discard(session, storage, document)
    # Les passages indexés de l'ancienne version devront être recalculés par le worker IA.
    return document, previous


def link_document_to_memory(
    session: Session, ctx: RequestContext, *, document_id: UUID, memory_id: UUID
) -> DocumentSource:
    """Rattacher un document déjà stocké (ex. issu d'un import) à une fiche mémoire."""
    # Verrou sur le document d'abord, puis sur la fiche : deux rattachements simultanés
    # du même document vers deux fiches ne peuvent pas réussir tous les deux.
    document = get_document(session, document_id, for_update=True)
    if document.is_temporary or document.kind == DocumentKind.SEARCH_PAGE:
        raise DocumentServiceError(422, "kind_not_allowed", "Ce document ne peut pas être rattaché à un mémoire.")
    if document.status not in ACTIVE_STATUSES:
        raise DocumentServiceError(409, "document_inactive", "Un document archivé ou rejeté ne peut pas être rattaché.")
    if document.memory_id is not None and document.memory_id != memory_id:
        raise DocumentServiceError(
            409, "document_already_linked", "Ce document est déjà rattaché à un autre mémoire."
        )
    _get_memory(session, memory_id, for_update=True)
    if document.kind == DocumentKind.MEMORY_PDF:
        current = current_memory_pdf(session, memory_id)
        if current is not None and current.id != document.id:
            raise DocumentServiceError(
                409, "memory_already_has_pdf", "Ce mémoire possède déjà un PDF : utilisez le remplacement."
            )
    previous_memory = document.memory_id
    document.memory_id = memory_id
    record_audit(
        session,
        actor_id=ctx.actor.id,
        action="document.link",
        target_type="document",
        target_id=document.id,
        outcome="success",
        details={"memory_id": str(memory_id), "previous_memory_id": str(previous_memory) if previous_memory else None},
        request_id=ctx.request_id,
    )
    session.commit()
    return document


def archive_document(
    session: Session, ctx: RequestContext, *, document_id: UUID, reason: str | None = None
) -> DocumentSource:
    """Archivage logique : le fichier reste en zone privée mais n'est plus servi."""
    document = get_document(session, document_id)
    if document.status == DocumentStatus.ARCHIVED:
        raise DocumentServiceError(409, "already_archived", "Ce document est déjà archivé.")
    previous_status = document.status
    document.status = DocumentStatus.ARCHIVED
    record_audit(
        session,
        actor_id=ctx.actor.id,
        action="document.archive",
        target_type="document",
        target_id=document.id,
        outcome="success",
        details={"previous_status": previous_status.value, "reason": (reason or "")[:500] or None},
        request_id=ctx.request_id,
    )
    session.commit()
    return document


def _status_before_archive(session: Session, document: DocumentSource) -> DocumentStatus:
    """Statut du document avant son archivage, lu dans le journal d'audit.

    La restauration rend ce statut : elle ne déclare pas « prêt » un fichier que
    l'import n'avait pas encore validé. Sans trace, on retient « received » (prudent).
    """
    entries = session.scalars(
        select(AuditLog)
        .where(AuditLog.action.in_(("document.archive", "document.replace")))
        .order_by(AuditLog.created_at.desc())
    ).all()
    doc_id = str(document.id)
    for entry in entries:
        details = entry.details or {}
        if entry.action == "document.archive" and entry.target_id == doc_id:
            value = details.get("previous_status")
        elif entry.action == "document.replace" and details.get("previous_document_id") == doc_id:
            value = details.get("previous_status")
        else:
            continue
        if value in (DocumentStatus.READY.value, DocumentStatus.RECEIVED.value):
            return DocumentStatus(value)
        break
    return DocumentStatus.RECEIVED


def restore_document(
    session: Session, storage: PrivateStorage, ctx: RequestContext, *, document_id: UUID
) -> DocumentSource:
    """Restaurer un document archivé ; pour un PDF de mémoire, il redevient la version servie.

    - même verrou que le remplacement (la fiche), pour qu'une seule version reste active ;
    - le fichier est vérifié (taille + SHA-256) avant de retirer la version en service ;
    - l'historique des versions n'est pas réécrit : ``version`` et ``replaces_id`` restent
      ceux d'origine, la version servie est simplement la seule active.
    """
    document = get_document(session, document_id)
    if document.kind == DocumentKind.MEMORY_PDF and document.memory_id is not None:
        _get_memory(session, document.memory_id, for_update=True)
    document = get_document(session, document_id, for_update=True)
    if document.status != DocumentStatus.ARCHIVED:
        raise DocumentServiceError(409, "not_archived", "Seul un document archivé peut être restauré.")

    report = storage.verify(
        document.storage_key, expected_size=document.size_bytes, expected_sha256=document.sha256
    )
    if not report.ok:
        raise DocumentServiceError(
            409, "restore_file_unusable",
            "Le fichier de cette version est absent ou altéré : la version en service est conservée.",
        )

    superseded: list[DocumentSource] = []
    if document.kind == DocumentKind.MEMORY_PDF and document.memory_id is not None:
        superseded = list(
            session.scalars(
                select(DocumentSource).where(
                    DocumentSource.memory_id == document.memory_id,
                    DocumentSource.kind == DocumentKind.MEMORY_PDF,
                    DocumentSource.status.in_(ACTIVE_STATUSES),
                    DocumentSource.id != document.id,
                )
            ).all()
        )
        for other in superseded:
            other.status = DocumentStatus.ARCHIVED
    document.status = _status_before_archive(session, document)
    record_audit(
        session,
        actor_id=ctx.actor.id,
        action="document.restore",
        target_type="document",
        target_id=document.id,
        outcome="success",
        details={
            "restored_status": document.status.value,
            "superseded_document_ids": [str(d.id) for d in superseded],
        },
        request_id=ctx.request_id,
    )
    session.commit()
    return document


# --------------------------------------------------------------------- références
def check_storage_references(
    session: Session, storage: PrivateStorage, *, verify_hashes: bool
) -> dict[str, object]:
    """Comparer la base et le disque : fichiers manquants, altérés ou orphelins."""
    documents = session.scalars(select(DocumentSource)).all()
    known_keys: set[str] = set()
    missing: list[UUID] = []
    size_mismatches: list[UUID] = []
    hash_mismatches: list[UUID] = []
    for document in documents:
        known_keys.add(document.storage_key)
        report = storage.verify(
            document.storage_key,
            expected_size=document.size_bytes,
            expected_sha256=document.sha256,
            full=verify_hashes,
        )
        if not report.exists:
            missing.append(document.id)
        elif not report.size_ok:
            size_mismatches.append(document.id)
        elif report.sha256_ok is False:
            hash_mismatches.append(document.id)
    orphans = sum(1 for key in storage.iter_keys() if key not in known_keys)
    return {
        # Sain : chaque référence pointe vers un fichier intact ET aucun fichier privé
        # n'est hors référence (copie oubliée, base restaurée plus ancienne que le disque).
        "healthy": not (missing or size_mismatches or hash_mismatches or orphans),
        "checked_documents": len(documents),
        "verified_hashes": verify_hashes,
        "missing_files": missing,
        "size_mismatches": size_mismatches,
        "hash_mismatches": hash_mismatches,
        "orphan_files": orphans,
    }
