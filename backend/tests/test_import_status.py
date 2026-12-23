from backend.db.models.identity import User
from backend.db.models.ingestion import DocumentSource, ImportBatch, ProcessingJob
from backend.domain.enums import (
    AccountStatus,
    BatchStatus,
    DocumentKind,
    DocumentStatus,
    JobStatus,
    JobType,
)
from backend.services.imports.service import _sync_batch_status


def test_batch_status_flushes_job_updates_before_aggregating(session):
    user = User(
        full_name="Personnel test",
        email="import-status-test@example.test",
        password_hash="not-used-in-this-test",
        account_status=AccountStatus.ACTIVE,
    )
    batch = ImportBatch(
        created_by=user,
        status=BatchStatus.RUNNING,
        total_files=1,
        processed_files=0,
        succeeded_files=0,
        failed_files=0,
    )
    document = DocumentSource(
        uploaded_by=user,
        original_filename="test.pdf",
        media_type="application/pdf",
        kind=DocumentKind.MEMORY_PDF,
        status=DocumentStatus.READY,
        size_bytes=1,
        sha256="a" * 64,
        storage_key="imports/test/test.pdf",
    )
    job = ProcessingJob(
        batch=batch,
        document=document,
        requested_by=user,
        job_type=JobType.MEMORY_IMPORT,
        status=JobStatus.RUNNING,
        progress=10,
    )
    session.add_all([user, batch, document, job])
    session.flush()

    # The production session factory uses autoflush=False, as does this fixture.
    job.status = JobStatus.SUCCEEDED
    job.progress = 100
    _sync_batch_status(session, batch.id)

    assert batch.status == BatchStatus.COMPLETED
    assert batch.processed_files == 1
    assert batch.succeeded_files == 1


def test_batch_status_counts_failed_files(session):
    user = User(
        full_name="Personnel test",
        email="import-failed-test@example.test",
        password_hash="not-used-in-this-test",
        account_status=AccountStatus.ACTIVE,
    )
    batch = ImportBatch(
        created_by=user,
        status=BatchStatus.RUNNING,
        total_files=3,
        processed_files=0,
        succeeded_files=0,
        failed_files=0,
    )
    jobs = []
    for index, status in enumerate((JobStatus.SUCCEEDED, JobStatus.FAILED, JobStatus.NOT_RECOGNIZED)):
        document = DocumentSource(
            uploaded_by=user,
            original_filename=f"test-{index}.pdf",
            media_type="application/pdf",
            kind=DocumentKind.MEMORY_PDF,
            status=DocumentStatus.READY,
            size_bytes=1,
            sha256=str(index) * 64,
            storage_key=f"imports/test/test-{index}.pdf",
        )
        jobs.append(
            ProcessingJob(
                batch=batch,
                document=document,
                requested_by=user,
                job_type=JobType.MEMORY_IMPORT,
                status=status,
                progress=100,
            )
        )
    session.add_all([user, batch, *jobs])
    session.flush()

    _sync_batch_status(session, batch.id)

    assert batch.status == BatchStatus.COMPLETED_WITH_ERRORS
    assert batch.succeeded_files == 1
    assert batch.failed_files == 2
