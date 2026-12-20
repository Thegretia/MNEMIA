"""Génération de catalogue.csv (contrat du cahier des charges §8.3)."""
import csv
import io
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.db.models.ingestion import ProcessingJob
from backend.domain.enums import JobStatus, JobType

COLUMNS = ["doc_id", "titre", "auteurs", "encadrants", "annee", "type"]
MULTI_VALUE_SEPARATOR = ";"


def _clean(value: object) -> str:
    """Texte brut, avec une protection contre les formules quand le CSV est ouvert dans Excel."""
    text = "" if value is None else str(value).strip()
    return "'" + text if text[:1] in ("=", "+", "@") else text


def _join(values: object) -> str:
    if not values:
        return ""
    return MULTI_VALUE_SEPARATOR.join(_clean(v) for v in values if _clean(v))


def _doc_id(job: ProcessingJob, used: set[str]) -> str:
    """doc_id = nom du fichier sans extension (§6.4) ; suffixé par l'empreinte en cas de collision."""
    stem = Path(job.document.original_filename).stem or str(job.document.id)
    if stem in used:
        stem = f"{stem}_{job.document.sha256[:8]}"
    used.add(stem)
    return stem


def build_rows(
    session: Session, batch_id: UUID | None = None, job_ids: list[UUID] | None = None
) -> list[dict[str, str]]:
    """Une ligne par document traité. Les traitements échoués n'ont pas de ligne :
    leur statut et leur erreur restent consultables sur le traitement lui-même."""
    query = (
        select(ProcessingJob)
        .where(
            ProcessingJob.job_type == JobType.MEMORY_IMPORT,
            ProcessingJob.status.in_([JobStatus.SUCCEEDED, JobStatus.NOT_RECOGNIZED]),
        )
        .options(
            selectinload(ProcessingJob.document),
            selectinload(ProcessingJob.extraction_result),
        )
        .order_by(ProcessingJob.created_at, ProcessingJob.id)
    )
    if batch_id is not None:
        query = query.where(ProcessingJob.batch_id == batch_id)

    if job_ids is not None:
        query = query.where(ProcessingJob.id.in_(job_ids))

    rows: list[dict[str, str]] = []
    used_ids: set[str] = set()
    for job in session.scalars(query):
        if job.extraction_result is None:
            continue
        fields = job.extraction_result.fields_normalized or {}
        rows.append(
            {
                "doc_id": _doc_id(job, used_ids),
                "titre": _clean(fields.get("titre")),
                "auteurs": _join(fields.get("auteurs")),
                "encadrants": _join(fields.get("encadrants")),
                "annee": _clean(fields.get("annee")),
                "type": "memoire" if job.status == JobStatus.SUCCEEDED else "autre",
            }
        )
    return rows


def csv_bytes(rows: list[dict[str, str]], excel: bool = False) -> bytes:
    """UTF-8 sans BOM ; avec excel=True, un BOM est ajouté pour qu'Excel lise bien les accents."""
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=COLUMNS, lineterminator="\r\n")
    writer.writeheader()
    writer.writerows(rows)
    return buffer.getvalue().encode("utf-8-sig" if excel else "utf-8")


def write_catalogue(
    session: Session,
    output_path: Path,
    batch_id: UUID | None = None,
    excel: bool = False,
    job_ids: list[UUID] | None = None,
) -> int:
    """Écrit catalogue.csv et renvoie le nombre de lignes."""
    rows = build_rows(session, batch_id, job_ids)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(csv_bytes(rows, excel))
    return len(rows)