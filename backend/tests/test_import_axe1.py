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
        "prediction": {
            "classification": {
                "label_predit": "memoire",
                "score_cnn": 0.91,
                "score_texte": 0.95,
                "score_fusion": 0.94,
                "seuil": 0.50,
                "modalites": ["image", "texte"],
            },
            "detection": {
                "boites": [{"classe": "THEME", "x0": 1, "y0": 2, "x1": 3, "y1": 4}]
            },
        },
        "extraction": {
            "source": "natif",
            "champs": {
                "theme": {"valeur": "Étude des réseaux", "brut": "ETUDE DES RESEAUX", "confiance": 0.9},
                "auteurs": {"valeur": ["Awa Ngono"], "brut": "Awa Ngono", "confiance": 0.8},
                "encadrants": {"valeur": ["Paul Mbarga"], "brut": "Paul Mbarga", "confiance": 0.7},
                "annee": {"valeur": "2025", "brut": "2025", "confiance": 0.95},
                "resume": {"valeur": "Résumé de démonstration.", "brut": "Résumé de démonstration.", "confiance": 0.6},
            },
        },
        "type_pdf": "numerique",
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
        assert saved_job.model_versions["axis1"] == "v1.2.0"
        assert saved_document.status == DocumentStatus.READY
        assert identifier is not None and identifier.doc_id == "MNM-400001"
        assert saved_job.model_versions["axis1_doc_id"] == identifier.doc_id
        assert memory.theme == "Étude des réseaux"
        assert memory.year == 2025
        assert memory.abstract == "Résumé de démonstration."
        assert memory.publication_status == PublicationStatus.NEEDS_REVIEW
        assert memory.review_status == ReviewStatus.NOT_REVIEWED
        assert result.classification_scores["score_cnn"] == 0.91
        assert result.zones[0]["classe"] == "THEME"
        assert result.fields_normalized["authors"] == ["Awa Ngono"]
        assert result.fields_raw["axis1_doc_id"] == identifier.doc_id
        assert saved_job.model_versions["warnings"] == []
