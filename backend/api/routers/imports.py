"""Staff routes for asynchronous single and batch PDF imports."""

from __future__ import annotations

import csv
import logging
from io import StringIO
from typing import Annotated
from uuid import UUID, uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Header,
    HTTPException,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.core.config import Settings, get_settings
from backend.db.models.identity import User
from backend.db.session import get_db
from backend.schemas.imports import ImportBatchRead, import_batch_read
from backend.services.imports import service
from backend.services.imports.service import StagedPdf
from backend.services.imports.tasks import validate_import_pdf
from backend.services.rate_limit import enforce_rate_limit

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/staff/imports", tags=["Imports (personnel)"])
StaffUser = Annotated[
    User, Depends(require_roles("admin_staff", "administrator", "super_admin"))
]
DbSession = Annotated[Session, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]
IdempotencyKey = Annotated[
    str,
    Header(
        alias="Idempotency-Key",
        min_length=1,
        max_length=120,
        description="Clé stable à réutiliser si le même envoi doit être renvoyé après une coupure.",
    ),
]


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, service.ImportConflict):
        return HTTPException(status.HTTP_409_CONFLICT, detail=str(error))
    if isinstance(error, service.ImportNotFound):
        return HTTPException(status.HTTP_404_NOT_FOUND, detail="Lot ou fichier introuvable.")
    if isinstance(error, service.ImportRetryDenied):
        return HTTPException(
            status.HTTP_409_CONFLICT,
            detail="Ce fichier n’est pas relançable. Un PDF rejeté doit être envoyé de nouveau.",
        )
    return HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Import impossible.")


def _stage_files(
    uploads: list[UploadFile], settings: Settings, batch_id: UUID
) -> list[StagedPdf]:
    if not uploads:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Ajoute au moins un PDF.")
    if len(uploads) > settings.max_import_files_per_batch:
        raise HTTPException(
            413,
            detail=f"Un lot accepte au plus {settings.max_import_files_per_batch} fichiers.",
        )

    staged: list[StagedPdf] = []
    remaining = settings.max_import_batch_bytes
    try:
        for upload in uploads:
            item = service.stage_pdf_upload(
                stream=upload.file,
                filename=upload.filename,
                content_type=upload.content_type,
                settings=settings,
                batch_id=batch_id,
                remaining_batch_bytes=remaining,
            )
            staged.append(item)
            remaining = max(0, remaining - item.size_bytes)
    except Exception:
        service.discard_staged_uploads(settings, staged)
        raise
    return staged


def _enqueue_pending(session: Session, batch_id: UUID) -> None:
    for job_id in service.queued_job_ids(session, batch_id):
        try:
            validate_import_pdf.delay(str(job_id))
        except Exception:
            logger.exception("Impossible d’envoyer le job d’import %s à Celery.", job_id)
            service.mark_queue_failure(session, job_id)


def _read_owned_batch(session: Session, user: User, batch_id: UUID) -> ImportBatchRead:
    try:
        batch = service.load_owned_batch(session, batch_id, user.id)
    except service.ImportNotFound as error:
        raise _http_error(error) from error
    return import_batch_read(batch)


def _submit(
    *,
    uploads: list[UploadFile],
    user: User,
    session: Session,
    settings: Settings,
    idempotency_key: str,
    response: Response,
) -> ImportBatchRead:
    batch_id = uuid4()
    staged = _stage_files(uploads, settings, batch_id)
    try:
        persisted_id, _replayed = service.create_import_batch(
            session,
            user,
            staged,
            idempotency_key,
            settings,
            batch_id,
        )
    except service.ImportConflict as error:
        raise _http_error(error) from error
    except Exception as error:
        logger.exception("Échec de création du lot d’import.")
        raise _http_error(error) from error

    _enqueue_pending(session, persisted_id)
    response.headers["Location"] = f"/api/v1/staff/imports/{persisted_id}"
    return _read_owned_batch(session, user, persisted_id)


@router.post(
    "/single",
    response_model=ImportBatchRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Importer un PDF",
    description=(
        "Stocke le PDF en privé puis le confie au worker. Le worker vérifie sa lisibilité et "
        "crée une fiche vide à vérifier; OCR et extraction de métadonnées restent en attente de l’axe 1."
    ),
    responses={
        409: {"description": "Clé d’idempotence réutilisée pour un autre contenu."},
        429: {"description": "Limite d’import atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def import_single_pdf(
    file: Annotated[UploadFile, File(description="PDF de 50 Mio maximum.")],
    request: Request,
    user: StaffUser,
    session: DbSession,
    settings: AppSettings,
    idempotency_key: IdempotencyKey,
    response: Response,
) -> ImportBatchRead:
    enforce_rate_limit(
        request,
        settings,
        action="import",
        ip_limit=None,
        subject=str(user.id),
        subject_limit=settings.import_rate_limit_per_user,
        window_seconds=settings.import_rate_window_seconds,
    )
    return _submit(
        uploads=[file],
        user=user,
        session=session,
        settings=settings,
        idempotency_key=idempotency_key,
        response=response,
    )


@router.post(
    "/batch",
    response_model=ImportBatchRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Importer plusieurs PDF dans un lot",
    description=(
        "Chaque fichier reçoit son propre DocumentSource et son job. Une fiche vide à vérifier "
        "est créée si le PDF est lisible. Une erreur sur un fichier n’annule pas les autres. "
        "Réutilise la même clé Idempotency-Key uniquement pour rejouer le même lot."
    ),
    responses={
        409: {"description": "Clé d’idempotence réutilisée pour un autre contenu."},
        429: {"description": "Limite d’import atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def import_pdf_batch(
    files: Annotated[
        list[UploadFile], File(description="PDF; chaque fichier fait au plus 50 Mio.")
    ],
    request: Request,
    user: StaffUser,
    session: DbSession,
    settings: AppSettings,
    idempotency_key: IdempotencyKey,
    response: Response,
) -> ImportBatchRead:
    enforce_rate_limit(
        request,
        settings,
        action="import",
        ip_limit=None,
        subject=str(user.id),
        subject_limit=settings.import_rate_limit_per_user,
        window_seconds=settings.import_rate_window_seconds,
    )
    return _submit(
        uploads=files,
        user=user,
        session=session,
        settings=settings,
        idempotency_key=idempotency_key,
        response=response,
    )


@router.get(
    "/{batch_id}",
    response_model=ImportBatchRead,
    summary="Consulter l’avancement d’un lot d’import",
    description=(
        "Retourne l’état global et l’état, l’identifiant de fiche et l’erreur éventuelle "
        "de chaque fichier."
    ),
)
def read_import_batch(batch_id: UUID, user: StaffUser, session: DbSession) -> ImportBatchRead:
    return _read_owned_batch(session, user, batch_id)


@router.post(
    "/jobs/{job_id}/retry",
    response_model=ImportBatchRead,
    summary="Relancer un fichier en échec technique",
    description=(
        "Relance les échecs temporaires de worker ou de Redis. Un PDF illisible, trop gros ou invalide "
        "doit être corrigé puis envoyé de nouveau."
    ),
    responses={
        409: {"description": "Le job n’est pas relançable."},
        429: {"description": "Limite d’import atteinte; consulter Retry-After."},
        503: {"description": "Redis, requis pour limiter les essais, est indisponible."},
    },
)
def retry_import_file(
    job_id: UUID,
    request: Request,
    user: StaffUser,
    session: DbSession,
    settings: AppSettings,
) -> ImportBatchRead:
    enforce_rate_limit(
        request,
        settings,
        action="import",
        ip_limit=None,
        subject=str(user.id),
        subject_limit=settings.import_rate_limit_per_user,
        window_seconds=settings.import_rate_window_seconds,
    )
    try:
        batch_id, retry_job_id = service.retry_import_job(session, job_id, user.id)
    except (service.ImportNotFound, service.ImportRetryDenied) as error:
        raise _http_error(error) from error
    try:
        validate_import_pdf.delay(str(retry_job_id))
    except Exception:
        logger.exception("Impossible de relancer le job d’import %s.", retry_job_id)
        service.mark_queue_failure(session, retry_job_id)
    return _read_owned_batch(session, user, batch_id)


def _safe_cell(value: object) -> str:
    if value is None:
        return ""
    text = str(value)
    first = text.lstrip(" \t\r\n")[:1]
    if first in {"=", "+", "-", "@"} or (first and ord(first) < 32):
        return "'" + text
    return text


@router.get(
    "/{batch_id}/catalogue.csv",
    response_class=Response,
    summary="Générer catalogue.csv pour un lot",
    description=(
        "Exporte les fiches créées par les PDF lisibles, avec leurs métadonnées disponibles "
        "au moment de la requête."
    ),
)
def export_batch_catalogue(batch_id: UUID, user: StaffUser, session: DbSession) -> Response:
    _read_owned_batch(session, user, batch_id)
    output = StringIO(newline="")
    output.write("\ufeff")
    writer = csv.writer(output, delimiter=";", lineterminator="\r\n")
    writer.writerow(
        [
            "memory_id",
            "filename",
            "theme",
            "resume",
            "annee",
            "filiere",
            "auteurs",
            "encadrants",
            "publication_status",
            "review_status",
            "document_status",
            "import_status",
            "error_code",
            "error_message",
        ]
    )
    for job, document, memory in service.catalogue_csv_rows(session, batch_id):
        participants = sorted(memory.participants, key=lambda item: item.position)
        authors = [
            link.person.full_name
            for link in participants
            if link.participant_type.value == "author"
        ]
        supervisors = [
            link.person.full_name
            for link in participants
            if link.participant_type.value == "supervisor"
        ]
        writer.writerow(
            [
                str(memory.id),
                _safe_cell(document.original_filename),
                _safe_cell(memory.theme),
                _safe_cell(memory.abstract),
                memory.year if memory.year is not None else "",
                _safe_cell(memory.program.code if memory.program else None),
                _safe_cell("; ".join(authors)),
                _safe_cell("; ".join(supervisors)),
                memory.publication_status.value,
                memory.review_status.value,
                document.status.value,
                job.status.value,
                _safe_cell(job.error_code),
                _safe_cell(job.error_message),
            ]
        )
    return Response(
        content=output.getvalue().encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="catalogue.csv"',
            "Cache-Control": "private, no-store",
            "X-Content-Type-Options": "nosniff",
        },
    )
