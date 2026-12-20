import csv
import io
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import sessionmaker

from backend import cli as cli_module
from backend.api.routers import imports as imports_router
from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.db.models.ingestion import (
    DocumentSource,
    ExtractionResult,
    ImportBatch,
    ProcessingJob,
)
from backend.db.seed import seed_initial_data
from backend.domain.enums import (
    BatchStatus,
    DocumentStatus,
    JobStatus,
    ParticipantType,
    PublicationStatus,
    ReviewStatus,
)
from backend.schemas.imports import FileOutcome
from backend.services.catalogue_csv import build_rows, csv_bytes, write_catalogue
from backend.services.imports import (
    JobNotRetryable,
    ProcessingOutput,
    create_import,
    requeue_stale_jobs,
    retry_job,
    run_batch,
    run_job,
    stub_processor,
)

ADMIN_EMAIL = "admin@mnemia.org"
ADMIN_PASSWORD = "MNEMIA-test-super-admin-2026!"
CATALOGUE_HEADER = "doc_id,titre,auteurs,encadrants,annee,type"


# --------------------------------------------------------------------------
# Outils
# --------------------------------------------------------------------------


def pdf(label: str) -> bytes:
    """Un faux PDF : seule la signature compte pour le contrôle de format."""
    return b"%PDF-1.4\n" + label.encode()


def count(session, model) -> int:
    return session.scalar(select(func.count()).select_from(model))


def content_based_processor(path):
    """Décide selon le contenu du fichier : « AUTRE » donne un document non reconnu."""
    if b"AUTRE" in path.read_bytes():
        return ProcessingOutput(decision="autre")
    return ProcessingOutput(
        decision="memoire",
        scores={"fusion": 0.9},
        fields={
            "titre": "ÉTUDE DU SYSTÈME",
            "auteurs": ["NGONO Jean", "DUPONT Paul"],
            "encadrants": ["Dr. NOULAPEU Armielle"],
            "annee": "2019",
        },
    )


@pytest.fixture(autouse=True)
def isolated_storage(settings, tmp_path):
    """Les fichiers de test vont dans un dossier temporaire, jamais dans le dépôt."""
    settings.storage_root = tmp_path / "documents"


@pytest.fixture(autouse=True)
def background_tasks_use_test_database(monkeypatch, engine, settings):
    """Les tâches d'arrière-plan de la route utilisent la base de test, pas PostgreSQL."""
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(imports_router, "get_session_factory", lambda: factory)
    monkeypatch.setattr(imports_router, "get_settings", lambda: settings)


@pytest.fixture
def admin(session):
    seed_initial_data(
        session,
        email=ADMIN_EMAIL,
        password=ADMIN_PASSWORD,
        full_name="MNEMIA Test Super Admin",
    )
    session.commit()
    return session.scalar(select(User).where(User.email == ADMIN_EMAIL))


# --------------------------------------------------------------------------
# Réception : idempotence et isolation des erreurs
# --------------------------------------------------------------------------


def test_accepted_files_create_queued_jobs_and_are_stored(session, settings, admin):
    batch, results = create_import(
        session, settings, admin, [("a.pdf", pdf("A")), ("b.pdf", pdf("B"))]
    )
    session.commit()

    assert [r.outcome for r in results] == [FileOutcome.ACCEPTED, FileOutcome.ACCEPTED]
    assert batch.total_files == 2
    assert batch.status == BatchStatus.QUEUED
    assert count(session, ProcessingJob) == 2
    assert all(job.status == JobStatus.QUEUED for job in session.scalars(select(ProcessingJob)))
    for document in session.scalars(select(DocumentSource)):
        assert (settings.storage_root / document.storage_key).exists()


def test_same_file_twice_is_a_duplicate_not_a_second_job(session, settings, admin):
    _, first = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()
    _, second = create_import(session, settings, admin, [("copie.pdf", pdf("A"))])
    session.commit()

    assert second[0].outcome == FileOutcome.DUPLICATE
    assert second[0].job_id == first[0].job_id
    assert count(session, ProcessingJob) == 1
    assert count(session, DocumentSource) == 1


def test_a_rejected_file_does_not_stop_the_others(session, settings, admin):
    batch, results = create_import(
        session,
        settings,
        admin,
        [("note.txt", b"bonjour"), ("vide.pdf", b""), ("ok.pdf", pdf("A"))],
    )
    session.commit()

    assert [r.outcome for r in results] == [
        FileOutcome.REJECTED,
        FileOutcome.REJECTED,
        FileOutcome.ACCEPTED,
    ]
    assert "Format non accepté" in results[0].reason
    assert batch.total_files == 1


def test_a_file_over_the_size_limit_is_rejected(session, settings, admin):
    settings.max_upload_bytes = 10
    _, results = create_import(session, settings, admin, [("gros.pdf", b"%PDF-" + b"x" * 50)])

    assert results[0].outcome == FileOutcome.REJECTED
    assert "dépasse" in results[0].reason


def test_replaying_an_idempotency_key_creates_nothing_new(session, settings, admin):
    first, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))], "cle-1")
    session.commit()
    second, results = create_import(session, settings, admin, [("a.pdf", pdf("A"))], "cle-1")
    session.commit()

    assert second.id == first.id
    assert results[0].outcome == FileOutcome.DUPLICATE
    assert count(session, ImportBatch) == 1
    assert count(session, ProcessingJob) == 1


# --------------------------------------------------------------------------
# Traitement : fiche « à vérifier », erreurs isolées, reprise
# --------------------------------------------------------------------------


def test_processing_creates_a_review_fiche_for_each_memory(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("these.pdf", pdf("A"))])
    session.commit()

    run_batch(session, settings, batch.id, content_based_processor)

    memory = session.scalar(select(Memory))
    job = session.scalar(select(ProcessingJob))
    document = session.scalar(select(DocumentSource))
    assert batch.status == BatchStatus.COMPLETED
    assert (batch.total_files, batch.processed_files, batch.succeeded_files) == (1, 1, 1)
    assert job.status == JobStatus.SUCCEEDED
    assert job.progress == 100
    assert memory.theme == "ÉTUDE DU SYSTÈME"
    assert memory.year == 2019
    assert memory.publication_status == PublicationStatus.NEEDS_REVIEW  # RG02
    assert memory.review_status == ReviewStatus.NOT_REVIEWED
    assert document.memory_id == memory.id
    assert document.status == DocumentStatus.READY
    authors = [p for p in memory.participants if p.participant_type == ParticipantType.AUTHOR]
    supervisors = [p for p in memory.participants if p.participant_type == ParticipantType.SUPERVISOR]
    assert [p.person.full_name for p in authors] == ["NGONO Jean", "DUPONT Paul"]  # RG05
    assert [p.person.full_name for p in supervisors] == ["Dr. NOULAPEU Armielle"]


def test_unread_fields_stay_empty_with_the_stub_processor(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()

    run_batch(session, settings, batch.id, stub_processor)

    memory = session.scalar(select(Memory))
    assert memory.theme == ""  # RG06 : rien n'est inventé
    assert memory.year is None
    assert memory.participants == []


def test_a_document_classified_other_creates_no_fiche(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("facture.pdf", pdf("AUTRE"))])
    session.commit()

    run_batch(session, settings, batch.id, content_based_processor)

    assert session.scalar(select(ProcessingJob)).status == JobStatus.NOT_RECOGNIZED
    assert session.scalar(select(DocumentSource)).status == DocumentStatus.REJECTED
    assert batch.status == BatchStatus.COMPLETED
    assert count(session, Memory) == 0


def test_one_failing_file_does_not_stop_the_batch(session, settings, admin):
    batch, _ = create_import(
        session, settings, admin, [("a.pdf", pdf("A")), ("b.pdf", pdf("B"))]
    )
    session.commit()
    calls = {"n": 0}

    def flaky(path):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("OCR en panne")
        return content_based_processor(path)

    run_batch(session, settings, batch.id, flaky)

    failed = session.scalar(select(ProcessingJob).where(ProcessingJob.status == JobStatus.FAILED))
    assert batch.status == BatchStatus.COMPLETED_WITH_ERRORS
    assert (batch.succeeded_files, batch.failed_files, batch.processed_files) == (1, 1, 2)
    assert failed.error_code == "RuntimeError"
    assert "OCR en panne" in failed.error_message
    assert count(session, Memory) == 1


def test_a_failure_in_the_middle_leaves_nothing_half_written(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()

    def breaks_while_saving(path):
        # « auteurs » n'est pas une liste : l'erreur survient après le début de l'écriture.
        return ProcessingOutput(decision="memoire", fields={"titre": "X", "auteurs": 123})

    run_batch(session, settings, batch.id, breaks_while_saving)

    assert session.scalar(select(ProcessingJob)).status == JobStatus.FAILED
    assert session.scalar(select(ProcessingJob)).error_code == "TypeError"
    assert count(session, Memory) == 0
    assert count(session, ExtractionResult) == 0


def test_running_a_finished_job_again_creates_no_second_fiche(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()
    run_batch(session, settings, batch.id, content_based_processor)
    job = session.scalar(select(ProcessingJob))

    run_job(session, settings, job.id, content_based_processor)
    run_batch(session, settings, batch.id, content_based_processor)

    assert count(session, Memory) == 1
    assert count(session, ExtractionResult) == 1


def test_a_failed_job_can_be_retried_and_then_succeeds(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()

    def broken(path):
        raise RuntimeError("OCR en panne")

    run_batch(session, settings, batch.id, broken)
    job = session.scalar(select(ProcessingJob))
    assert job.status == JobStatus.FAILED
    assert batch.status == BatchStatus.FAILED

    retry_job(session, job.id)
    session.commit()
    assert job.status == JobStatus.QUEUED
    assert job.error_code is None
    assert batch.status == BatchStatus.QUEUED

    run_batch(session, settings, batch.id, content_based_processor)
    assert job.status == JobStatus.SUCCEEDED
    assert batch.status == BatchStatus.COMPLETED
    assert count(session, Memory) == 1


def test_only_failed_or_cancelled_jobs_can_be_retried(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()
    run_batch(session, settings, batch.id, content_based_processor)
    job = session.scalar(select(ProcessingJob))

    with pytest.raises(JobNotRetryable):
        retry_job(session, job.id)
    with pytest.raises(LookupError):
        retry_job(session, uuid4())


# --------------------------------------------------------------------------
# catalogue.csv
# --------------------------------------------------------------------------


def test_catalogue_has_one_row_per_processed_document(session, settings, admin, tmp_path):
    batch, _ = create_import(
        session,
        settings,
        admin,
        [("memoire_a.pdf", pdf("A")), ("facture.pdf", pdf("AUTRE"))],
    )
    session.commit()
    run_batch(session, settings, batch.id, content_based_processor)

    rows = {row["doc_id"]: row for row in build_rows(session)}
    assert set(rows) == {"memoire_a", "facture"}
    assert rows["memoire_a"]["auteurs"] == "NGONO Jean;DUPONT Paul"
    assert rows["memoire_a"]["encadrants"] == "Dr. NOULAPEU Armielle"
    assert rows["memoire_a"]["annee"] == "2019"
    assert rows["memoire_a"]["type"] == "memoire"
    assert rows["facture"]["type"] == "autre"

    output = tmp_path / "out" / "catalogue.csv"
    assert write_catalogue(session, output) == 2
    assert output.read_text(encoding="utf-8").splitlines()[0] == CATALOGUE_HEADER


def test_catalogue_encoding_and_failed_documents(session, settings, admin):
    batch, _ = create_import(
        session, settings, admin, [("a.pdf", pdf("A")), ("b.pdf", pdf("B"))]
    )
    session.commit()
    calls = {"n": 0}

    def first_one_fails(path):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("panne")
        return content_based_processor(path)

    run_batch(session, settings, batch.id, first_one_fails)
    rows = build_rows(session)

    assert len(rows) == 1  # le document échoué n'a pas de ligne
    plain = csv_bytes(rows)
    assert not plain.startswith(b"\xef\xbb\xbf")  # UTF-8 sans BOM
    assert "ÉTUDE DU SYSTÈME" in plain.decode("utf-8")
    assert csv_bytes(rows, excel=True).startswith(b"\xef\xbb\xbf")


def test_catalogue_neutralises_spreadsheet_formulas(session, settings, admin):
    batch, _ = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()

    def formula(path):
        return ProcessingOutput(decision="memoire", fields={"titre": "=2+2"})

    run_batch(session, settings, batch.id, formula)

    parsed = list(csv.DictReader(io.StringIO(csv_bytes(build_rows(session)).decode("utf-8"))))
    assert parsed[0]["titre"] == "'=2+2"


# --------------------------------------------------------------------------
# Routes
# --------------------------------------------------------------------------


def login(client) -> dict[str, str]:
    response = client.post(
        "/api/v1/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}


def post_files(client, csrf, named_files, extra_headers=None):
    return client.post(
        "/api/v1/imports",
        files=[("files", (name, data, "application/octet-stream")) for name, data in named_files],
        headers={**csrf, **(extra_headers or {})},
    )


def test_import_routes_require_a_session(client):
    response = client.post(
        "/api/v1/imports",
        files=[("files", ("a.pdf", pdf("A"), "application/pdf"))],
    )
    assert response.status_code == 401
    assert client.get("/api/v1/imports/catalogue.csv").status_code == 401
    assert client.get(f"/api/v1/imports/{uuid4()}").status_code == 401


def test_import_requires_the_csrf_token(client, admin):
    login(client)
    response = client.post(
        "/api/v1/imports",
        files=[("files", ("a.pdf", pdf("A"), "application/pdf"))],
    )
    assert response.status_code == 403


def test_import_then_follow_progress_then_download_the_catalogue(client, admin):
    csrf = login(client)

    response = post_files(client, csrf, [("these.pdf", pdf("A"))])
    assert response.status_code == 202, response.text
    body = response.json()
    assert body["total_files"] == 1
    assert body["files"][0]["outcome"] == "accepted"

    batch = client.get(f"/api/v1/imports/{body['batch_id']}")
    assert batch.status_code == 200
    assert batch.json()["status"] == "completed"
    assert batch.json()["succeeded_files"] == 1
    assert len(batch.json()["jobs"]) == 1

    catalogue = client.get("/api/v1/imports/catalogue.csv")
    assert catalogue.status_code == 200
    assert "text/csv" in catalogue.headers["content-type"]
    assert "catalogue.csv" in catalogue.headers["content-disposition"]
    rows = list(csv.DictReader(io.StringIO(catalogue.text)))
    assert rows == [
        {
            "doc_id": "these",
            "titre": "",
            "auteurs": "",
            "encadrants": "",
            "annee": "",
            "type": "memoire",
        }
    ]

    with_bom = client.get("/api/v1/imports/catalogue.csv", params={"excel": "true"})
    assert with_bom.content.startswith(b"\xef\xbb\xbf")


def test_sending_the_same_file_twice_reports_a_duplicate(client, admin):
    csrf = login(client)
    first = post_files(client, csrf, [("a.pdf", pdf("A"))]).json()
    second = post_files(client, csrf, [("copie.pdf", pdf("A"))]).json()

    assert second["files"][0]["outcome"] == "duplicate"
    assert second["files"][0]["job_id"] == first["files"][0]["job_id"]


def test_a_bad_file_is_reported_without_failing_the_request(client, admin):
    csrf = login(client)
    response = post_files(client, csrf, [("note.txt", b"bonjour"), ("ok.pdf", pdf("A"))])

    assert response.status_code == 202
    outcomes = [f["outcome"] for f in response.json()["files"]]
    assert outcomes == ["rejected", "accepted"]


def test_the_same_idempotency_key_returns_the_same_batch(client, admin):
    csrf = login(client)
    headers = {"Idempotency-Key": "cle-abc"}
    first = post_files(client, csrf, [("a.pdf", pdf("A"))], headers).json()
    second = post_files(client, csrf, [("a.pdf", pdf("A"))], headers).json()

    assert second["batch_id"] == first["batch_id"]


def test_unknown_batch_and_job(client, admin):
    csrf = login(client)

    assert client.get(f"/api/v1/imports/{uuid4()}").status_code == 404
    assert client.post(f"/api/v1/imports/jobs/{uuid4()}/retry", headers=csrf).status_code == 404


def test_retry_of_a_finished_job_is_refused_with_409(client, admin):
    csrf = login(client)
    job_id = post_files(client, csrf, [("a.pdf", pdf("A"))]).json()["files"][0]["job_id"]

    response = client.post(f"/api/v1/imports/jobs/{job_id}/retry", headers=csrf)
    assert response.status_code == 409


# --------------------------------------------------------------------------
# Reprise après interruption (RG10)
# --------------------------------------------------------------------------


def test_interrupted_job_is_resumed_without_duplicate(session, settings, admin):
    batch, results = create_import(
        session, settings, admin, [("a.pdf", pdf("A")), ("b.pdf", pdf("B"))]
    )
    session.commit()
    first_id, second_id = results[0].job_id, results[1].job_id

    # Le premier fichier est traité normalement ; le serveur « plante » pendant le second.
    run_job(session, settings, first_id, content_based_processor)
    stuck = session.get(ProcessingJob, second_id)
    stuck.status = JobStatus.RUNNING
    stuck.started_at = datetime.now(UTC) - timedelta(hours=1)
    session.commit()

    assert requeue_stale_jobs(session, batch.id) == 1
    session.commit()
    run_batch(session, settings, batch.id, content_based_processor)

    jobs = list(session.scalars(select(ProcessingJob)))
    assert len(jobs) == 2
    assert all(job.status == JobStatus.SUCCEEDED for job in jobs)
    # Aucun doublon : une fiche et un résultat par document.
    assert count(session, Memory) == 2
    assert count(session, ExtractionResult) == 2


def test_recently_started_job_is_not_taken_over(session, settings, admin):
    batch, results = create_import(session, settings, admin, [("a.pdf", pdf("A"))])
    session.commit()

    job = session.get(ProcessingJob, results[0].job_id)
    job.status = JobStatus.RUNNING
    job.started_at = datetime.now(UTC) - timedelta(minutes=1)  # encore en cours, a priori
    session.commit()

    assert requeue_stale_jobs(session, batch.id) == 0
    assert session.get(ProcessingJob, job.id).status == JobStatus.RUNNING


# --------------------------------------------------------------------------
# Commande dossier -> catalogue.csv
# --------------------------------------------------------------------------


def test_cli_turns_a_folder_into_catalogue_and_is_rerunnable(
    monkeypatch, session, engine, settings, admin, tmp_path
):
    factory = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    monkeypatch.setattr(cli_module, "get_session_factory", lambda: factory)
    monkeypatch.setattr(cli_module, "get_settings", lambda: settings)

    folder = tmp_path / "entree"
    folder.mkdir()
    (folder / "these1.pdf").write_bytes(pdf("A"))
    (folder / "facture.pdf").write_bytes(pdf("AUTRE"))
    (folder / "note.txt").write_bytes(b"bonjour")  # refusé : ni PDF, ni image
    output = tmp_path / "sortie" / "catalogue.csv"

    code = cli_module.run(folder, output, ADMIN_EMAIL, processor=content_based_processor)

    assert code == 0
    lines = output.read_text(encoding="utf-8").splitlines()
    assert lines[0] == CATALOGUE_HEADER
    assert len(lines) == 3  # en-tête + 2 documents ; le .txt n'a pas de ligne
    rows = {line.split(",")[0]: line for line in lines[1:]}
    assert rows["these1"].endswith(",memoire")
    assert rows["facture"].endswith(",autre")

    # Relancer la commande : même catalogue, aucun doublon.
    first_content = output.read_text(encoding="utf-8")
    assert cli_module.run(folder, output, ADMIN_EMAIL, processor=content_based_processor) == 0
    assert output.read_text(encoding="utf-8") == first_content
    assert count(session, ProcessingJob) == 2
    assert count(session, Memory) == 1