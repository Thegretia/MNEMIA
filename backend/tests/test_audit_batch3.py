"""Contre-audit : LOW-3 (404 uniforme), MED-12 (entretien des imports), MED-13 (doublons), LOW-8, LOW-9, LOW-10."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError
from sqlalchemy import select

from backend.db.models.audit import AuditLog
from backend.db.models.ingestion import DocumentSource, ImportBatch, ProcessingJob
from backend.domain.enums import (
    AccessLevel,
    AccountStatus,
    BatchStatus,
    DocumentKind,
    DocumentStatus,
    JobStatus,
    JobType,
    PublicationStatus,
)
from backend.domain.names import normalize_person_name
from backend.schemas.memory_review import MemoryCreate
from backend.services import memory_publication
from backend.services.admin import accounts as admin_accounts
from backend.services.admin.common import AdminError
from backend.services.imports import maintenance
from backend.storage import private
from backend.tests.search_factories import TEST_PASSWORD, make_memory, make_user

NOW = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)


# --- LOW-3 -----------------------------------------------------------------------------------------------------------

@pytest.fixture
def student_client(client, session):
    user = make_user(session, ("student",))
    session.commit()
    client.post("/api/v1/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    return client


@pytest.mark.parametrize(
    "build",
    [
        lambda s: make_memory(s, "Confidentiel", access=AccessLevel.CONFIDENTIAL),
        lambda s: make_memory(s, "Sous embargo", access=AccessLevel.EMBARGOED, embargo_until=date(2999, 1, 1)),
        lambda s: make_memory(s, "Non publié", status=PublicationStatus.UNPUBLISHED),
    ],
)
def test_hidden_memory_answers_exactly_like_a_missing_one(student_client, session, build):
    hidden = build(session)
    missing = uuid4()
    for path in ("/api/v1/memoires/{}/pdf", "/api/v1/memories/{}/access-check", "/api/v1/memoires/{}"):
        a = student_client.get(path.format(hidden.id))
        b = student_client.get(path.format(missing))
        assert (a.status_code, a.json()["detail"]) == (b.status_code, b.json()["detail"]) == (404, "Mémoire introuvable."), path


# --- MED-12 ----------------------------------------------------------------------------------------------------------

def _job(session, user, *, status, started_at, document_status=DocumentStatus.RECEIVED, updated_at=None):
    batch = ImportBatch(
        created_by_id=user.id, status=BatchStatus.RUNNING, idempotency_key=uuid4().hex,
        total_files=1, processed_files=0, succeeded_files=0, failed_files=0,
    )
    document = DocumentSource(
        uploaded_by_id=user.id, original_filename="a.pdf", media_type="application/pdf", kind=DocumentKind.MEMORY_PDF,
        status=document_status, size_bytes=4, sha256=uuid4().hex + uuid4().hex, storage_key=f"imports/{uuid4().hex}.pdf",
    )
    session.add_all([batch, document])
    session.flush()
    job = ProcessingJob(
        batch_id=batch.id, document_id=document.id, requested_by_id=user.id, job_type=JobType.MEMORY_IMPORT,
        status=status, progress=10, started_at=started_at, idempotency_key=uuid4().hex,
    )
    session.add(job)
    session.commit()
    if updated_at is not None:
        document.updated_at = updated_at
        session.commit()
    return batch, document, job


def test_stale_running_jobs_are_failed_and_the_batch_is_closed(session, settings):
    staff = make_user(session, ("admin_staff",))
    batch, document, stale = _job(session, staff, status=JobStatus.RUNNING, started_at=NOW - timedelta(hours=2))
    _batch2, _doc2, fresh = _job(session, staff, status=JobStatus.RUNNING, started_at=NOW - timedelta(minutes=2))

    assert maintenance.recover_stale_jobs(session, settings, NOW) == 1
    session.commit()
    session.refresh(stale), session.refresh(fresh), session.refresh(document), session.refresh(batch)
    assert stale.status == JobStatus.FAILED and stale.error_code == maintenance.STALE_ERROR_CODE
    assert document.status == DocumentStatus.REJECTED
    assert batch.failed_files == 1 and batch.processed_files == 1 and batch.status == BatchStatus.FAILED
    assert fresh.status == JobStatus.RUNNING  # un job récent n'est pas touché


def test_rejected_pdfs_are_purged_after_the_retention_delay(session, settings, tmp_path):
    settings.storage_root = tmp_path / "docs"
    settings.storage_backend = "filesystem"
    staff = make_user(session, ("admin_staff",))
    old_cutoff = datetime.now(UTC) - timedelta(days=settings.rejected_pdf_retention_days + 1)
    _b1, old, _j1 = _job(session, staff, status=JobStatus.FAILED, started_at=None,
                         document_status=DocumentStatus.REJECTED, updated_at=old_cutoff)
    _b2, recent, _j2 = _job(session, staff, status=JobStatus.FAILED, started_at=None,
                            document_status=DocumentStatus.REJECTED)
    _b3, ready, _j3 = _job(session, staff, status=JobStatus.SUCCEEDED, started_at=None,
                           document_status=DocumentStatus.READY, updated_at=old_cutoff)
    for document in (old, recent, ready):
        private.save_private_file(settings.storage_root, document.storage_key, b"%PDF-", settings)

    assert maintenance.purge_rejected_pdfs(session, settings) == 1
    session.commit()
    session.refresh(old)
    assert old.expires_at is not None
    assert (settings.storage_root / old.storage_key).exists() is False
    assert (settings.storage_root / recent.storage_key).exists() and (settings.storage_root / ready.storage_key).exists()
    assert maintenance.purge_rejected_pdfs(session, settings) == 0  # idempotent


# --- MED-13 ----------------------------------------------------------------------------------------------------------

def test_duplicates_are_found_by_theme_or_by_year_and_shared_author(session):
    base = make_memory(session, "Étude de la détection", year=2026, authors=("Awa Ndiaye",))
    same_theme = make_memory(session, "ETUDE DE LA DETECTION", year=2020, authors=("Autre Personne",))
    same_author = make_memory(session, "Autre sujet", year=2026, authors=("Awa Ndiaye",))
    other_year = make_memory(session, "Encore un autre", year=2019, authors=("Awa Ndiaye",))
    archived = make_memory(session, "Étude de la détection", status=PublicationStatus.ARCHIVED)
    unrelated = make_memory(session, "Rien à voir", year=2026, authors=("Quelqu'un D'autre",))
    session.commit()

    found = {item.id: item.reason for item in memory_publication.find_duplicates(session, base)}
    assert found == {same_theme.id: "Même thème", same_author.id: "Même année et au moins un auteur en commun"}
    assert other_year.id not in found and archived.id not in found and unrelated.id not in found


# --- LOW-8 / LOW-9 ---------------------------------------------------------------------------------------------------

def test_reactivating_an_unverified_account_needs_force(session):
    admin = make_user(session, ("administrator",))
    target = make_user(session, ("student",))
    target.account_status = AccountStatus.DISABLED
    target.email_verified_at = None
    session.commit()
    with pytest.raises(AdminError) as error:
        admin_accounts.reactivate_account(session, admin, target)
    assert error.value.status_code == 409
    admin_accounts.reactivate_account(session, admin, target, force=True)
    assert target.account_status == AccountStatus.ACTIVE


def test_memory_inputs_are_bounded_and_long_names_are_truncated():
    with pytest.raises(ValidationError):
        MemoryCreate(theme="x" * 501)
    with pytest.raises(ValidationError):
        MemoryCreate(theme="Thème", authors=["Auteur"] * 21)
    assert MemoryCreate(theme="Thème", abstract="a" * 10_000)
    assert len(normalize_person_name("Œuvre " * 100)) <= 180
    assert normalize_person_name("Cœur Œdipe") == "coeur oedipe"


# --- LOW-10 ----------------------------------------------------------------------------------------------------------

def test_indexing_a_document_is_written_to_the_audit_log(client, session, settings):
    from backend.services.chatbot import rag
    from backend.services.chatbot.rag import PageText

    staff = make_user(session, ("admin_staff",))
    memory = make_memory(session, "Un mémoire", pdf=True, uploader=staff)
    document = session.scalar(select(DocumentSource).where(DocumentSource.memory_id == memory.id))
    document.status = DocumentStatus.RECEIVED

    class Embeddings:
        def token_count(self, _text):
            return 3

        def embed(self, texts):
            return [[1.0, 0.0, 0.0] for _ in texts]

    session.commit()
    original = rag.get_embedding_provider
    rag.get_embedding_provider = lambda _s: Embeddings()
    try:
        rag.index_page_texts(session, staff, memory, document, [PageText(page_number=1, text="Un texte exploitable.")], settings)
    finally:
        rag.get_embedding_provider = original
    entry = session.scalar(select(AuditLog).where(AuditLog.action == "memory.index"))
    assert entry is not None and entry.actor_id == staff.id and entry.target_id == str(memory.id)
    assert entry.details["chunks"] == 1 and entry.details["document_id"] == str(document.id)
