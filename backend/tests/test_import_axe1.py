from io import BytesIO
from uuid import uuid4

from pypdf import PdfWriter
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.core.config import Settings
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.db.models.ingestion import (
    Axis1DocumentIdentifier,
    DocumentSource,
    ExtractionResult,
    ImportBatch,
    ProcessingJob,
)
from backend.domain.enums import (
    BatchStatus,
    AccountStatus,
    DocumentKind,
    DocumentStatus,
    JobStatus,
    JobType,
    PublicationStatus,
    ReviewStatus,
)
from backend.services.imports import service


def _valid_pdf() -> bytes:
    output = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    writer.write(output)
    return output.getvalue()


def _pipeline_result() -> dict:
    return {
        "contract_version": "1.0",
        "status": "succeeded",
        "error_code": None,
        "error_message": None,
        "model_versions": {"pipeline": "v1.2.0", "fallback_used": False, "detection": "yolo", "ocr": "tesseract"},
        "memory": {
            "theme": "Étude des réseaux",
            "abstract": "Résumé de démonstration.",
            "year": 2025,
            "authors": [{"full_name": "Awa Ngono", "source_text": "Awa Ngono"}],
            "supervisors": [{"full_name": "Paul Mbarga", "source_text": "Paul Mbarga"}],
            "program_code": None,
        },
        "extraction": {
            "classification_scores": {
                "label": "memory",
                "score": 0.94,
                "threshold": 0.50,
                "image_score": 0.91,
                "text_score": 0.95,
                "modalities": ["image", "text"],
            },
            "zones": [{"field": "theme", "page": 1, "zone": [0.1, 0.2, 0.3, 0.1], "origin": "model"}],
            "fields_raw": {"theme": "ETUDE DES RESEAUX"},
            "fields_normalized": {"theme": {"value": "Étude des réseaux", "confidence": 0.9, "state": "detecte"}, "authors": ["Awa Ngono"]},
        },
        "confidence": 0.85,
        "review_reasons": [],
        "document": {"support": "digital_pdf", "page_count": 1, "page_rotation": 0, "image_quality": None, "text_source": "native_text"},
        "timings": {"total_seconds": 0.5, "cpu_seconds": {}},
    }


def test_import_worker_persists_axe1_fields_and_stable_identifier(
    engine, session, monkeypatch
):
    staff = User(
        full_name="Personnel test",
        email=f"axe1-{uuid4().hex[:8]}@example.test",
        password_hash="not-used",
        account_status=AccountStatus.ACTIVE,
    )
    batch = ImportBatch(created_by=staff, status=BatchStatus.QUEUED, total_files=1)
    document = DocumentSource(
        uploaded_by=staff,
        original_filename="memoire-test.pdf",
        media_type="application/pdf",
        kind=DocumentKind.MEMORY_PDF,
        status=DocumentStatus.RECEIVED,
        size_bytes=len(_valid_pdf()),
        sha256="a" * 64,
        storage_key="imports/test/memoire-test.pdf",
    )
    job = ProcessingJob(
        batch=batch,
        document=document,
        requested_by=staff,
        job_type=JobType.MEMORY_IMPORT,
        status=JobStatus.QUEUED,
        progress=0,
    )
    session.add_all([staff, batch, document, job])
    session.commit()
    job_id = job.id

    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(service, "get_session_factory", lambda: factory)
    monkeypatch.setattr(service, "read_private_file", lambda *_args: _valid_pdf())
    from backend.services.imports import axe1_pipeline

    monkeypatch.setattr(axe1_pipeline, "analyze_pdf", lambda *_args, **_kwargs: _pipeline_result())
    settings = Settings(
        app_env="test",
        database_url="sqlite+pysqlite:///:memory:",
        jwt_secret_key="unit-test-secret-not-used-outside-the-test-suite-2026",
    )

    service.process_import_job(job_id, settings)

    with Session(engine, autoflush=False, expire_on_commit=False) as verify:
        saved_job = verify.get(ProcessingJob, job_id)
        saved_document = verify.get(DocumentSource, document.id)
        memory = verify.get(Memory, saved_document.memory_id)
        identifier = verify.scalar(
            select(Axis1DocumentIdentifier).where(
                Axis1DocumentIdentifier.document_id == saved_document.id
            )
        )
        result = verify.scalar(select(ExtractionResult).where(ExtractionResult.job_id == job_id))
        assert saved_job.status == JobStatus.SUCCEEDED
        assert saved_job.model_versions["pipeline"] == "v1.2.0"
        assert saved_document.status == DocumentStatus.READY
        assert identifier is not None and identifier.doc_id == "MNM-400001"
        assert saved_job.model_versions["axis1_doc_id"] == identifier.doc_id
        assert memory.theme == "Étude des réseaux"
        assert memory.year == 2025
        assert memory.abstract == "Résumé de démonstration."
        assert memory.publication_status == PublicationStatus.NEEDS_REVIEW
        assert memory.review_status == ReviewStatus.NOT_REVIEWED
        assert result.classification_scores["image_score"] == 0.91
        assert result.zones[0]["field"] == "theme"
        assert result.fields_normalized["authors"] == ["Awa Ngono"]
        assert result.fields_raw["axis1_doc_id"] == identifier.doc_id
        assert result.fields_raw["fields"]["theme"] == "ETUDE DES RESEAUX"
        assert saved_job.model_versions["axis1_contract"] == "1.0"
