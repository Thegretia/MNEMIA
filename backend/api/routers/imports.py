from typing import Annotated
from uuid import UUID

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Header,
    HTTPException,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from backend.api.dependencies import require_roles
from backend.core.config import Settings, get_settings
from backend.db.models.identity import User
from backend.db.models.ingestion import ImportBatch
from backend.db.session import get_db, get_session_factory
from backend.schemas.imports import BatchRead, FileOutcome, ImportCreated, RetryResult
from backend.services.catalogue_csv import build_rows, csv_bytes
from backend.services.imports import (
    JobNotRetryable,
    Processor,
    create_import,
    retry_job,
    run_batch,
    run_job,
    stub_processor,
)

router = APIRouter(prefix="/imports", tags=["Imports"])
StaffUser = Annotated[User, Depends(require_roles("admin_staff"))]
MAX_FILES_PER_REQUEST = 50


def get_processor() -> Processor:
    """Point de branchement de l'IA : remplacer stub_processor par le processeur d'ai-service."""
    return stub_processor


def _run_batch_task(batch_id: UUID, processor: Processor) -> None:
    # Session propre : celle de la requête est fermée quand la réponse est partie.
    with get_session_factory()() as session:
        run_batch(session, get_settings(), batch_id, processor)


def _run_job_task(job_id: UUID, processor: Processor) -> None:
    with get_session_factory()() as session:
        run_job(session, get_settings(), job_id, processor)
        session.commit()


@router.post(
    "",
    response_model=ImportCreated,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Importer un ou plusieurs fichiers",
    description=(
        "Reçoit des PDF, JPG ou PNG (50 Mo max chacun) et lance leur traitement en arrière-plan. "
        "Un fichier refusé ou déjà connu (même empreinte SHA-256) n'empêche pas les autres. "
        "Chaque document reconnu devient une fiche « à vérifier ». "
        "L'en-tête facultatif Idempotency-Key permet de rejouer la requête sans créer de doublon."
    ),
)
def create_import_route(
    user: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    settings: Annotated[Settings, Depends(get_settings)],
    processor: Annotated[Processor, Depends(get_processor)],
    background: BackgroundTasks,
    files: Annotated[list[UploadFile], File(description="Un ou plusieurs fichiers.")],
    idempotency_key: Annotated[
        str | None, Header(alias="Idempotency-Key", max_length=120)
    ] = None,
) -> ImportCreated:
    if not files:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Aucun fichier reçu.")
    if len(files) > MAX_FILES_PER_REQUEST:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            f"Trop de fichiers : {MAX_FILES_PER_REQUEST} au maximum par envoi.",
        )

    limit = settings.max_upload_bytes
    # On lit une octet de plus que la limite : suffisant pour détecter un fichier trop gros.
    payload = [(f.filename or "document", f.file.read(limit + 1)) for f in files]

    key = f"{user.id}:{idempotency_key}" if idempotency_key else None
    batch, results = create_import(session, settings, user, payload, key)
    session.commit()

    if any(r.outcome == FileOutcome.ACCEPTED for r in results):
        background.add_task(_run_batch_task, batch.id, processor)
    return ImportCreated(batch_id=batch.id, total_files=len(payload), files=results)


# Déclarée avant /{batch_id}, sinon « catalogue.csv » serait lu comme un identifiant de lot.
@router.get(
    "/catalogue.csv",
    summary="Télécharger catalogue.csv",
    description="Une ligne par document traité. Option : limiter à un lot, ou ajouter un BOM pour Excel.",
    response_class=Response,
)
def download_catalogue(
    _: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    batch_id: UUID | None = None,
    excel: bool = False,
) -> Response:
    content = csv_bytes(build_rows(session, batch_id), excel)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="catalogue.csv"'},
    )


@router.get(
    "/{batch_id}",
    response_model=BatchRead,
    summary="Suivre l'avancement d'un lot",
)
def get_batch(
    batch_id: UUID,
    _: StaffUser,
    session: Annotated[Session, Depends(get_db)],
) -> ImportBatch:
    batch = session.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lot introuvable.")
    return batch


@router.post(
    "/jobs/{job_id}/retry",
    response_model=RetryResult,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Relancer un traitement échoué",
    description="Seul un traitement échoué ou annulé peut être relancé ; sinon la réponse est 409.",
)
def retry_job_route(
    job_id: UUID,
    _: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    processor: Annotated[Processor, Depends(get_processor)],
    background: BackgroundTasks,
) -> RetryResult:
    try:
        job = retry_job(session, job_id)
    except LookupError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Traitement introuvable.") from exc
    except JobNotRetryable as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    session.commit()
    background.add_task(_run_job_task, job.id, processor)
    return RetryResult(job_id=job.id, status=job.status)


@router.post(
    "/{batch_id}/resume",
    response_model=BatchRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Reprendre un import interrompu",
    description=(
        "Relance les traitements restés en attente ou abandonnés (serveur arrêté en cours de route). "
        "Les traitements déjà terminés ne sont jamais refaits. "
        "Avec force=true, tout traitement « en cours » est repris sans attendre le délai de sécurité."
    ),
)
def resume_batch_route(
    batch_id: UUID,
    _: StaffUser,
    session: Annotated[Session, Depends(get_db)],
    processor: Annotated[Processor, Depends(get_processor)],
    background: BackgroundTasks,
    force: bool = False,
) -> ImportBatch:
    batch = session.get(ImportBatch, batch_id)
    if batch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Lot introuvable.")
    requeue_stale_jobs(session, batch_id, timedelta(0) if force else STALE_AFTER)
    session.commit()
    session.refresh(batch)
    if any(job.status == JobStatus.QUEUED for job in batch.jobs):
        background.add_task(_run_batch_task, batch_id, processor)
    return batch