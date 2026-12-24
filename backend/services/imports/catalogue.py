"""Apply an Axe 1 catalogue CSV to documents already imported in a backend batch."""

from __future__ import annotations

import csv
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass
from io import StringIO
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource, ExtractionResult, ProcessingJob
from backend.db.repositories import memories as catalog
from backend.db.repositories.people import ParticipantInput
from backend.domain.enums import (
    DocumentStatus,
    JobStatus,
    JobType,
    PublicationStatus,
    ReviewStatus,
)

MAX_CATALOGUE_BYTES = 10 * 1024 * 1024
MAX_CATALOGUE_ROWS = 5_000
REQUIRED_COLUMNS = frozenset(
    {
        "doc_id",
        "filename",
        "theme",
        "auteurs",
        "encadrants",
        "annee",
        "resume",
        "type_pdf",
        "source_extraction",
    }
)
DOC_ID_PATTERN = re.compile(r"MNM-\d{6}\Z")
YEAR_PATTERN = re.compile(r"(?:19|20)\d{2}\Z")

CatalogueOutcome = Literal[
    "applied",
    "already_applied",
    "not_in_batch",
    "ambiguous_filename",
    "import_not_succeeded",
    "memory_not_pending",
    "conflict",
]


class CatalogueFileError(ValueError):
    """The uploaded file does not satisfy the Axe 1 catalogue contract."""


@dataclass(frozen=True)
class CatalogueEntry:
    doc_id: str
    filename: str
    sha256: str | None
    theme: str | None
    authors: tuple[str, ...]
    supervisors: tuple[str, ...]
    year: int | None
    abstract: str | None
    pdf_type: str
    extraction_source: str


@dataclass(frozen=True)
class CatalogueResultItem:
    doc_id: str
    filename: str
    outcome: CatalogueOutcome
    memory_id: UUID | None = None
    detail: str | None = None


@dataclass(frozen=True)
class CatalogueApplyResult:
    batch_id: UUID
    total_rows: int
    applied: int
    already_applied: int
    not_in_batch: int
    ambiguous_filename: int
    import_not_succeeded: int
    memory_not_pending: int
    conflicts: int
    items: tuple[CatalogueResultItem, ...]


def _clean(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def _people(value: str | None) -> tuple[str, ...]:
    return tuple(part.strip() for part in (value or "").split(";") if part.strip())


def _filename_key(value: str) -> str:
    return unicodedata.normalize("NFKC", value.strip()).casefold()


def parse_catalogue_csv(content: bytes) -> list[CatalogueEntry]:
    if not content:
        raise CatalogueFileError("Le fichier catalogue est vide.")
    if len(content) > MAX_CATALOGUE_BYTES:
        raise CatalogueFileError("Le fichier catalogue dépasse la limite de 10 Mio.")
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise CatalogueFileError("Le catalogue doit être encodé en UTF-8.") from error

    try:
        reader = csv.DictReader(StringIO(text, newline=""), strict=True)
        if reader.fieldnames is None:
            raise CatalogueFileError("Le catalogue ne contient pas d’en-tête.")
        headers = [header.strip() for header in reader.fieldnames]
        if len(headers) != len(set(headers)):
            raise CatalogueFileError("Le catalogue contient des colonnes en double.")
        missing = REQUIRED_COLUMNS.difference(headers)
        if missing:
            raise CatalogueFileError(
                "Colonnes obligatoires absentes : " + ", ".join(sorted(missing)) + "."
            )

        entries: list[CatalogueEntry] = []
        seen_doc_ids: set[str] = set()
        for row_number, row in enumerate(reader, start=2):
            if row_number - 1 > MAX_CATALOGUE_ROWS:
                raise CatalogueFileError(
                    f"Le catalogue dépasse la limite de {MAX_CATALOGUE_ROWS} lignes."
                )
            if None in row:
                raise CatalogueFileError(f"La ligne {row_number} contient trop de colonnes.")
            normalized = {str(key).strip(): value for key, value in row.items()}
            doc_id = (normalized.get("doc_id") or "").strip()
            filename = (normalized.get("filename") or "").strip()
            if not DOC_ID_PATTERN.fullmatch(doc_id):
                raise CatalogueFileError(
                    f"Identifiant doc_id invalide à la ligne {row_number}; format attendu : MNM-000001."
                )
            if doc_id in seen_doc_ids:
                raise CatalogueFileError(f"doc_id répété à la ligne {row_number} : {doc_id}.")
            seen_doc_ids.add(doc_id)
            if (
                not filename
                or len(filename) > 255
                or "/" in filename
                or "\\" in filename
                or any(ord(character) < 32 for character in filename)
            ):
                raise CatalogueFileError(
                    f"Nom de fichier invalide à la ligne {row_number}; un nom de fichier simple est requis."
                )
            sha256_text = (normalized.get("sha256") or "").strip().casefold()
            if sha256_text and not re.fullmatch(r"[0-9a-f]{64}", sha256_text):
                raise CatalogueFileError(
                    f"SHA-256 invalide à la ligne {row_number}; indique 64 caractères hexadécimaux ou laisse vide."
                )
            year_text = (normalized.get("annee") or "").strip()
            if year_text and not YEAR_PATTERN.fullmatch(year_text):
                raise CatalogueFileError(
                    f"Année invalide à la ligne {row_number}; indique une année sur quatre chiffres ou laisse vide."
                )
            pdf_type = (normalized.get("type_pdf") or "").strip().casefold()
            if pdf_type not in {"scan", "numerique"}:
                raise CatalogueFileError(
                    f"type_pdf invalide à la ligne {row_number}; valeur attendue : scan ou numerique."
                )
            extraction_source = (normalized.get("source_extraction") or "").strip()
            if not extraction_source or len(extraction_source) > 500:
                raise CatalogueFileError(
                    f"source_extraction invalide à la ligne {row_number}."
                )
            entries.append(
                CatalogueEntry(
                    doc_id=doc_id,
                    filename=filename,
                    sha256=sha256_text or None,
                    theme=_clean(normalized.get("theme")),
                    authors=_people(normalized.get("auteurs")),
                    supervisors=_people(normalized.get("encadrants")),
                    year=int(year_text) if year_text else None,
                    abstract=_clean(normalized.get("resume")),
                    pdf_type=pdf_type,
                    extraction_source=extraction_source,
                )
            )
    except csv.Error as error:
        raise CatalogueFileError("Le CSV est mal formé.") from error
    if not entries:
        raise CatalogueFileError("Le catalogue ne contient aucune fiche.")
    return entries


def _extraction_values(entry: CatalogueEntry) -> tuple[dict, dict]:
    raw = {
        "axis1_doc_id": entry.doc_id,
        "filename": entry.filename,
        "sha256": entry.sha256,
        "type_pdf": entry.pdf_type,
        "source_extraction": entry.extraction_source,
        "theme": entry.theme,
        "auteurs": list(entry.authors),
        "encadrants": list(entry.supervisors),
        "annee": entry.year,
        "resume": entry.abstract,
    }
    normalized = {
        "theme": entry.theme,
        "authors": list(entry.authors),
        "supervisors": list(entry.supervisors),
        "year": entry.year,
        "abstract": entry.abstract,
    }
    return raw, normalized


def _apply_entry(
    session: Session,
    actor: User,
    entry: CatalogueEntry,
    job: ProcessingJob,
    document: DocumentSource,
    memory: Memory,
    existing_result: ExtractionResult | None,
) -> CatalogueResultItem:
    if memory.publication_status != PublicationStatus.NEEDS_REVIEW or memory.review_status != ReviewStatus.NOT_REVIEWED:
        return CatalogueResultItem(
            entry.doc_id,
            entry.filename,
            "memory_not_pending",
            memory.id,
            "La fiche a déjà quitté l’état initial de vérification; aucune donnée n’a été remplacée.",
        )

    raw, normalized = _extraction_values(entry)
    # The backend's persisted identifier is canonical for this uploaded PDF. A
    # WhatsApp/catalogue export can have been produced in another batch, so keep
    # its doc_id as provenance instead of replacing the ID passed to Axe 1.
    canonical_doc_id = (
        existing_result.fields_raw.get("axis1_doc_id")
        if existing_result is not None
        else None
    ) or (
        document.axis1_identifier.doc_id
        if document.axis1_identifier is not None
        else entry.doc_id
    )
    source_catalogue = dict(raw)
    raw["axis1_doc_id"] = canonical_doc_id
    raw["catalogue_csv"] = source_catalogue
    if existing_result is not None:
        previous_catalogue = existing_result.fields_raw.get("catalogue_csv")
        # Older CSV imports stored the row directly in fields_raw. Accept an
        # exact replay of that representation while new writes use a nested source.
        if (
            previous_catalogue == source_catalogue
            and existing_result.fields_normalized == normalized
        ) or (
            previous_catalogue is None
            and existing_result.fields_raw.get("axis1_doc_id") == entry.doc_id
            and existing_result.fields_normalized == normalized
        ):
            return CatalogueResultItem(
                entry.doc_id, entry.filename, "already_applied", memory.id
            )

    catalog.update_memory(
        session,
        memory,
        {"theme": entry.theme, "abstract": entry.abstract, "year": entry.year},
        authors=[ParticipantInput(name, source_text=name) for name in entry.authors],
        supervisors=[ParticipantInput(name, source_text=name) for name in entry.supervisors],
    )
    if existing_result is None:
        session.add(
            ExtractionResult(
                job_id=job.id,
                document_id=document.id,
                classification_scores={},
                zones=[],
                fields_raw=raw,
                fields_normalized=normalized,
            )
        )
    else:
        existing_result.fields_raw = {
            **existing_result.fields_raw,
            "axis1_doc_id": canonical_doc_id,
            "catalogue_csv": source_catalogue,
        }
        existing_result.fields_normalized = normalized
    job.model_versions = {**job.model_versions, "axis1_catalogue_contract": "1.0"}
    session.add(
        AuditLog(
            actor_id=actor.id,
            action="memory.catalogue_import",
            target_type="memory",
            target_id=str(memory.id),
            outcome="success",
            details={
                "batch_id": str(job.batch_id),
                "document_id": str(document.id),
                "axis1_doc_id": entry.doc_id,
            },
        )
    )
    return CatalogueResultItem(entry.doc_id, entry.filename, "applied", memory.id)


def apply_catalogue_csv(
    session: Session,
    actor: User,
    batch_id: UUID,
    content: bytes,
) -> CatalogueApplyResult:
    entries = parse_catalogue_csv(content)
    jobs = session.execute(
        select(ProcessingJob, DocumentSource, Memory, ExtractionResult)
        .join(DocumentSource, ProcessingJob.document_id == DocumentSource.id)
        .outerjoin(Memory, DocumentSource.memory_id == Memory.id)
        .outerjoin(ExtractionResult, ExtractionResult.job_id == ProcessingJob.id)
        .where(ProcessingJob.batch_id == batch_id, ProcessingJob.job_type == JobType.MEMORY_IMPORT)
        .order_by(ProcessingJob.created_at, ProcessingJob.id)
    ).all()
    by_filename: dict[str, list[tuple[ProcessingJob, DocumentSource, Memory | None, ExtractionResult | None]]] = defaultdict(list)
    by_sha256: dict[str, list[tuple[ProcessingJob, DocumentSource, Memory | None, ExtractionResult | None]]] = defaultdict(list)
    for job, document, memory, result in jobs:
        item = (job, document, memory, result)
        filename_keys = {
            _filename_key(document.original_filename),
            _filename_key(document.source_filename or document.original_filename),
        }
        digest_keys = {
            document.sha256.casefold(),
            (document.source_sha256 or document.sha256).casefold(),
        }
        for key in filename_keys:
            by_filename[key].append(item)
        for key in digest_keys:
            by_sha256[key].append(item)

    csv_counts = Counter(_filename_key(entry.filename) for entry in entries)
    csv_sha_counts = Counter(
        entry.sha256 for entry in entries if entry.sha256 is not None
    )
    items: list[CatalogueResultItem] = []
    for entry in entries:
        key = _filename_key(entry.filename)
        if entry.sha256 is not None:
            matches = by_sha256.get(entry.sha256, [])
            if csv_sha_counts[entry.sha256] > 1 or len(matches) > 1:
                items.append(
                    CatalogueResultItem(
                        entry.doc_id,
                        entry.filename,
                        "ambiguous_filename",
                        detail="Cette empreinte SHA-256 apparaît sur plusieurs documents du lot.",
                    )
                )
                continue
        elif csv_counts[key] > 1 or len(by_filename.get(key, [])) > 1:
            items.append(
                CatalogueResultItem(
                    entry.doc_id,
                    entry.filename,
                    "ambiguous_filename",
                    detail="Ce nom apparaît plusieurs fois; le PDF correspondant doit être identifié explicitement.",
                )
            )
            continue
        else:
            matches = by_filename.get(key, [])
        if not matches:
            items.append(
                CatalogueResultItem(
                    entry.doc_id,
                    entry.filename,
                    "not_in_batch",
                    detail="Aucun document de ce nom ne se trouve dans ce lot.",
                )
            )
            continue
        job, document, memory, existing_result = matches[0]
        if (
            job.status != JobStatus.SUCCEEDED
            or document.status != DocumentStatus.READY
            or memory is None
            or document.memory_id is None
        ):
            items.append(
                CatalogueResultItem(
                    entry.doc_id,
                    entry.filename,
                    "import_not_succeeded",
                    document.memory_id,
                    "Le traitement du document n’est pas terminé avec succès.",
                )
            )
            continue
        items.append(
            _apply_entry(
                session, actor, entry, job, document, memory, existing_result
            )
        )

    session.commit()
    counts = Counter(item.outcome for item in items)
    return CatalogueApplyResult(
        batch_id=batch_id,
        total_rows=len(entries),
        applied=counts["applied"],
        already_applied=counts["already_applied"],
        not_in_batch=counts["not_in_batch"],
        ambiguous_filename=counts["ambiguous_filename"],
        import_not_succeeded=counts["import_not_succeeded"],
        memory_not_pending=counts["memory_not_pending"],
        conflicts=counts["conflict"],
        items=tuple(items),
    )
