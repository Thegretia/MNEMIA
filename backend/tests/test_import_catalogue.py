from __future__ import annotations

import csv
from io import StringIO
from uuid import uuid4

from sqlalchemy import select

from backend.db.models.catalog import Memory
from backend.db.models.ingestion import (
    Axis1DocumentIdentifier,
    DocumentSource,
    ExtractionResult,
    ImportBatch,
    ProcessingJob,
)
from backend.db.repositories.memories import create_memory
from backend.domain.enums import (
    BatchStatus,
    DocumentKind,
    DocumentStatus,
    JobStatus,
    JobType,
    PublicationStatus,
    ReviewStatus,
)
from backend.tests.search_factories import TEST_PASSWORD, make_user


HEADERS = [
    "doc_id",
    "filename",
    "sha256",
    "theme",
    "auteurs",
    "encadrants",
    "annee",
    "resume",
    "type_pdf",
    "source_extraction",
]


def catalogue_csv(rows: list[dict[str, str]]) -> bytes:
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=HEADERS)
    writer.writeheader()
    writer.writerows(rows)
    return output.getvalue().encode("utf-8-sig")


def row(doc_id: str, filename: str, *, theme: str = "Réseaux industriels") -> dict[str, str]:
    return {
        "doc_id": doc_id,
        "filename": filename,
        "sha256": "",
        "theme": theme,
        "auteurs": "Awa Ngono ; Paul Mbarga",
        "encadrants": "Marie Kamga",
        "annee": "2025",
        "resume": "Étude de réseaux industriels.",
        "type_pdf": "scan",
        "source_extraction": "ocr_tesseract+correction_manuelle",
    }


def make_completed_batch(session, user, filenames: list[str]):
    batch = ImportBatch(
        created_by_id=user.id,
        status=BatchStatus.COMPLETED,
        total_files=len(filenames),
        processed_files=len(filenames),
        succeeded_files=len(filenames),
        failed_files=0,
    )
    session.add(batch)
    session.flush()
    created = []
    for filename in filenames:
        memory = create_memory(session)
        document = DocumentSource(
            memory_id=memory.id,
            uploaded_by_id=user.id,
            original_filename=filename,
            media_type="application/pdf",
            kind=DocumentKind.MEMORY_PDF,
            status=DocumentStatus.READY,
            size_bytes=100,
            sha256=uuid4().hex + uuid4().hex,
            storage_key=f"imports/{batch.id}/{uuid4().hex}.pdf",
        )
        session.add(document)
        session.flush()
        job = ProcessingJob(
            batch_id=batch.id,
            document_id=document.id,
            requested_by_id=user.id,
            job_type=JobType.MEMORY_IMPORT,
            status=JobStatus.SUCCEEDED,
            progress=100,
            idempotency_key=uuid4().hex,
        )
        session.add(job)
        created.append((memory, document, job))
    session.commit()
    return batch, created


def login(client, user):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": user.email, "password": TEST_PASSWORD},
    )
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}


def test_catalogue_csv_enriches_matching_import_and_is_idempotent(client, session):
    staff = make_user(session, ("admin_staff",))
    batch, [(memory, document, job)] = make_completed_batch(session, staff, ["memoire-a.pdf"])
    headers = login(client, staff)
    url = f"/api/v1/staff/imports/{batch.id}/catalogue"
    payload = catalogue_csv([row("MNM-600001", document.original_filename)])

    first = client.post(url, headers=headers, files={"file": ("catalogue.csv", payload, "text/csv")})
    assert first.status_code == 200, first.text
    assert first.json()["applied"] == 1
    assert first.json()["items"][0]["memory_id"] == str(memory.id)

    session.refresh(memory)
    assert memory.theme == "Réseaux industriels"
    assert memory.abstract == "Étude de réseaux industriels."
    assert memory.year == 2025
    assert memory.publication_status == PublicationStatus.NEEDS_REVIEW
    assert memory.review_status == ReviewStatus.NOT_REVIEWED
    result = session.scalar(select(ExtractionResult).where(ExtractionResult.job_id == job.id))
    assert result is not None
    assert result.fields_raw["axis1_doc_id"] == "MNM-600001"
    assert result.fields_normalized["authors"] == ["Awa Ngono", "Paul Mbarga"]

    second = client.post(url, headers=headers, files={"file": ("catalogue.csv", payload, "text/csv")})
    assert second.status_code == 200, second.text
    assert second.json()["already_applied"] == 1


def test_catalogue_csv_does_not_guess_duplicate_filename_mapping(client, session):
    staff = make_user(session, ("admin_staff",))
    batch, [(memory, _document, _job)] = make_completed_batch(session, staff, ["CamScanner.pdf"])
    headers = login(client, staff)
    payload = catalogue_csv(
        [
            row("MNM-600001", "CamScanner.pdf", theme="Premier sujet"),
            row("MNM-600002", "CamScanner.pdf", theme="Deuxième sujet"),
        ]
    )

    response = client.post(
        f"/api/v1/staff/imports/{batch.id}/catalogue",
        headers=headers,
        files={"file": ("catalogue.csv", payload, "text/csv")},
    )

    assert response.status_code == 200, response.text
    assert response.json()["ambiguous_filename"] == 2
    session.refresh(memory)
    assert memory.theme is None


def test_catalogue_csv_uses_sha256_to_resolve_duplicate_filenames(client, session):
    staff = make_user(session, ("admin_staff",))
    batch, [(first_memory, first_document, _), (second_memory, second_document, _)] = (
        make_completed_batch(session, staff, ["CamScanner.pdf", "CamScanner.pdf"])
    )
    headers = login(client, staff)
    csv_row = row("MNM-600003", "CamScanner.pdf", theme="Mémoire identifié par hash")
    csv_row["sha256"] = second_document.sha256
    payload = catalogue_csv([csv_row])

    response = client.post(
        f"/api/v1/staff/imports/{batch.id}/catalogue",
        headers=headers,
        files={"file": ("catalogue.csv", payload, "text/csv")},
    )

    assert response.status_code == 200, response.text
    assert response.json()["applied"] == 1
    session.refresh(first_memory)
    session.refresh(second_memory)
    assert first_memory.theme is None
    assert second_memory.theme == "Mémoire identifié par hash"


def test_catalogue_csv_enriches_axis1_result_without_replacing_backend_doc_id(
    client, session
):
    staff = make_user(session, ("admin_staff",))
    batch, [(memory, document, job)] = make_completed_batch(
        session, staff, ["memoire-a.pdf"]
    )
    session.add(Axis1DocumentIdentifier(id=123, document_id=document.id))
    result = ExtractionResult(
        job_id=job.id,
        document_id=document.id,
        classification_scores={"score_fusion": 0.93, "label_predit": "memoire"},
        zones=[{"page": 1, "classe": "THEME"}],
        fields_raw={"axis1_doc_id": "MNM-400123", "fields": {"theme": "OCR"}},
        fields_normalized={"theme": "OCR"},
    )
    session.add(result)
    session.commit()
    headers = login(client, staff)
    url = f"/api/v1/staff/imports/{batch.id}/catalogue"
    payload = catalogue_csv([row("MNM-600001", document.original_filename)])

    response = client.post(
        url, headers=headers, files={"file": ("catalogue.csv", payload, "text/csv")}
    )

    assert response.status_code == 200, response.text
    assert response.json()["applied"] == 1
    session.refresh(memory)
    session.refresh(result)
    assert memory.theme == "Réseaux industriels"
    assert result.fields_raw["axis1_doc_id"] == "MNM-400123"
    assert result.fields_raw["catalogue_csv"]["axis1_doc_id"] == "MNM-600001"
    assert result.classification_scores["score_fusion"] == 0.93
    assert result.zones == [{"page": 1, "classe": "THEME"}]


def test_catalogue_csv_requires_csrf_and_rejects_bad_contract(client, session):
    staff = make_user(session, ("admin_staff",))
    batch, _ = make_completed_batch(session, staff, ["memoire-a.pdf"])
    login(client, staff)
    url = f"/api/v1/staff/imports/{batch.id}/catalogue"
    payload = catalogue_csv([row("MNM-600001", "memoire-a.pdf")])

    no_csrf = client.post(url, files={"file": ("catalogue.csv", payload, "text/csv")})
    assert no_csrf.status_code == 403

    invalid = client.post(
        url,
        headers={"X-CSRF-Token": client.cookies.get("mnemia_csrf")},
        files={"file": ("catalogue.csv", b"doc_id,filename\nMNM-600001,a.pdf\n", "text/csv")},
    )
    assert invalid.status_code == 422


def test_catalogue_csv_reports_files_not_in_batch(client, session):
    staff = make_user(session, ("admin_staff",))
    batch, _ = make_completed_batch(session, staff, ["uploaded.pdf"])
    headers = login(client, staff)
    payload = catalogue_csv([row("MNM-600001", "different.pdf")])

    response = client.post(
        f"/api/v1/staff/imports/{batch.id}/catalogue",
        headers=headers,
        files={"file": ("catalogue.csv", payload, "text/csv")},
    )

    assert response.status_code == 200, response.text
    assert response.json()["not_in_batch"] == 1
