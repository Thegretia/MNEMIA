"""Stockage privé des PDF : dépôt, consultation sécurisée, remplacement et références."""

from datetime import date, timedelta
from io import BytesIO
from uuid import UUID

import pytest
from sqlalchemy import select

from backend.core.security import hash_password
from backend.db.models.audit import AuditLog
from backend.db.models.catalog import Memory
from backend.db.models.identity import Role, User, UserRole
from backend.db.models.ingestion import DocumentSource
from backend.db.seed import seed_initial_data
from backend.domain.enums import (
    AccessLevel,
    AccountStatus,
    DocumentKind,
    DocumentStatus,
    PublicationStatus,
    ReviewStatus,
)
from backend.domain.file_types import FileRejected, inspect_upload, sanitize_filename
from backend.storage import InvalidStorageKey, LocalPrivateStorage, ObjectTooLarge


PASSWORD = "MNEMIA-test-password-2026!"
ADMIN_EMAIL = "admin@mnemia.org"


def make_pdf(label: str = "v1") -> bytes:
    body = f"1 0 obj<< /Title ({label}) >>endobj\n".encode() * 50
    return b"%PDF-1.4\n" + body + b"trailer<<>>\n%%EOF\n"


PNG_BYTES = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64 + b"IEND\xaeB`\x82"


# ----------------------------------------------------------------------- fixtures
@pytest.fixture
def accounts(session):
    seed_initial_data(session, email=ADMIN_EMAIL, password=PASSWORD, full_name="Super Admin")
    session.flush()
    roles = {role.code: role for role in session.scalars(select(Role)).all()}

    def add_user(email: str, role_code: str) -> User:
        user = User(
            full_name=email.split("@")[0],
            email=email,
            password_hash=hash_password(PASSWORD),
            account_status=AccountStatus.ACTIVE,
        )
        session.add(user)
        session.flush()
        session.add(UserRole(user_id=user.id, role_id=roles[role_code].id, is_active=True))
        return user

    users = {
        "student": add_user("etudiant@mnemia.org", "student"),
        "staff": add_user("agent@mnemia.org", "admin_staff"),
        "administrator": add_user("administrateur@mnemia.org", "administrator"),
    }
    session.commit()
    return users


def make_memory(session, *, published=True, access=AccessLevel.NORMAL, embargo_until=None) -> Memory:
    memory = Memory(
        theme="Classification de pages de garde",
        year=2026,
        publication_status=PublicationStatus.PUBLISHED if published else PublicationStatus.NEEDS_REVIEW,
        review_status=ReviewStatus.APPROVED if published else ReviewStatus.NOT_REVIEWED,
        access_level=access,
        embargo_until=embargo_until,
    )
    session.add(memory)
    session.commit()
    return memory


def login(client, email):
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}


def upload_pdf(client, headers, memory_id=None, content=None, name="memoire.pdf"):
    data = {"kind": "memory_pdf"}
    if memory_id:
        data["memory_id"] = str(memory_id)
    return client.post(
        "/api/v1/admin/documents",
        headers=headers,
        data=data,
        files={"file": (name, content or make_pdf(), "application/pdf")},
    )


def stored_files(settings):
    root = settings.storage_root / "private"
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


# ------------------------------------------------------------- règles pures
def test_file_inspection_uses_real_content_not_the_extension():
    common = {"max_bytes": 50 * 1024 * 1024, "kind": DocumentKind.MEMORY_PDF}
    ok = inspect_upload(filename="m.pdf", head=make_pdf()[:1024], tail=make_pdf()[-2048:],
                        size_bytes=len(make_pdf()), **common)
    assert ok.media_type == "application/pdf"

    cases = [
        ("virus.pdf", b"MZ\x90\x00 executable", b"", 100, "unsupported_content"),
        ("image.pdf", PNG_BYTES, PNG_BYTES, len(PNG_BYTES), "extension_mismatch"),
        ("script.sh", b"%PDF-1.4", b"%%EOF", 10, "unsupported_extension"),
        ("tronque.pdf", b"%PDF-1.4 ...", b"no end marker", 100, "unreadable_file"),
        ("gros.pdf", b"%PDF-1.4", b"%%EOF", 50 * 1024 * 1024 + 1, "file_too_large"),
        ("vide.pdf", b"", b"", 0, "empty_file"),
    ]
    for filename, head, tail, size, code in cases:
        with pytest.raises(FileRejected) as error:
            inspect_upload(filename=filename, head=head, tail=tail, size_bytes=size, **common)
        assert error.value.code == code


def test_filenames_never_carry_a_path():
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("C:\\Users\\x\\mémoire\x00.pdf") == "mémoire.pdf"
    assert sanitize_filename("") == "document"


# ------------------------------------------------------------- stockage disque
def test_local_storage_rejects_path_traversal_and_detects_tampering(tmp_path):
    storage = LocalPrivateStorage(tmp_path / "store")
    stored = storage.save(BytesIO(make_pdf()), max_bytes=10_000_000)
    assert stored.key.startswith("private/") and len(stored.key.rsplit("/", 1)[1]) == 32
    assert storage.verify(stored.key, expected_size=stored.size_bytes, expected_sha256=stored.sha256).ok

    for bad_key in ["../../secret", "private/2026/12/../../../x", "/etc/passwd", "private/2026/12/ABC"]:
        with pytest.raises(InvalidStorageKey):
            storage.open(bad_key)

    path = storage.root / stored.key
    path.write_bytes(path.read_bytes().replace(b"v1", b"XX"))  # même taille, contenu altéré
    report = storage.verify(stored.key, expected_size=stored.size_bytes, expected_sha256=stored.sha256)
    assert report.size_ok and report.sha256_ok is False and not report.ok

    with pytest.raises(ObjectTooLarge):
        storage.save(BytesIO(b"x" * 2048), max_bytes=1024)
    assert list((storage.root / ".incoming").iterdir()) == []  # pas de fichier partiel


# --------------------------------------------------------------------- API
def test_only_authorized_staff_can_store_files(client, session, accounts, settings):
    memory = make_memory(session)
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").status_code == 401

    headers = login(client, "etudiant@mnemia.org")
    response = upload_pdf(client, headers, memory.id)
    assert response.status_code == 403
    assert stored_files(settings) == []

    headers = login(client, "agent@mnemia.org")
    no_csrf = client.post("/api/v1/admin/documents", data={"kind": "memory_pdf"},
                          files={"file": ("m.pdf", make_pdf(), "application/pdf")})
    assert no_csrf.status_code == 403

    forged = upload_pdf(client, headers, memory.id, content=b"MZ not a pdf", name="faux.pdf")
    assert forged.status_code == 422
    assert forged.json()["detail"]["code"] == "unsupported_content"
    assert stored_files(settings) == []

    created = upload_pdf(client, headers, memory.id)
    assert created.status_code == 201, created.text
    body = created.json()["document"]
    assert body["is_current"] is True and body["version"] == 1
    assert "storage_key" not in body  # la référence interne n'est jamais exposée
    assert len(stored_files(settings)) == 1

    again = upload_pdf(client, headers, memory.id)
    assert again.status_code == 409


def test_published_pdf_is_streamed_with_safe_headers_and_ranges(client, session, accounts):
    memory = make_memory(session)
    content = make_pdf()
    upload_pdf(client, login(client, "agent@mnemia.org"), memory.id, content=content)

    login(client, "etudiant@mnemia.org")
    response = client.get(f"/api/v1/memoires/{memory.id}/pdf")
    assert response.status_code == 200
    assert response.content == content
    assert response.headers["content-type"] == "application/pdf"
    assert response.headers["cache-control"] == "private, no-store"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["content-disposition"].startswith("inline;")

    partial = client.get(f"/api/v1/memoires/{memory.id}/pdf", headers={"Range": "bytes=0-99"})
    assert partial.status_code == 206
    assert partial.content == content[:100]
    assert partial.headers["content-range"] == f"bytes 0-99/{len(content)}"

    tail = client.get(f"/api/v1/memoires/{memory.id}/pdf", headers={"Range": "bytes=-6"})
    assert tail.status_code == 206 and tail.content == content[-6:]

    outside = client.get(f"/api/v1/memoires/{memory.id}/pdf", headers={"Range": f"bytes={len(content)}-"})
    assert outside.status_code == 416

    download = client.get(f"/api/v1/memoires/{memory.id}/pdf?download=true")
    assert download.headers["content-disposition"].startswith("attachment;")


def test_every_file_access_checks_publication_confidentiality_and_embargo(client, session, accounts):
    tomorrow = date.today() + timedelta(days=1)
    yesterday = date.today() - timedelta(days=1)
    memories = {
        "unpublished": make_memory(session, published=False),
        "confidential": make_memory(session, access=AccessLevel.CONFIDENTIAL),
        "embargoed": make_memory(session, access=AccessLevel.EMBARGOED, embargo_until=tomorrow),
        "embargo_over": make_memory(session, access=AccessLevel.EMBARGOED, embargo_until=yesterday),
    }
    staff = login(client, "agent@mnemia.org")
    for memory in memories.values():
        assert upload_pdf(client, staff, memory.id).status_code == 201

    login(client, "etudiant@mnemia.org")
    expected = {"unpublished": 404, "confidential": 403, "embargoed": 403, "embargo_over": 200}
    for name, memory in memories.items():
        response = client.get(f"/api/v1/memoires/{memory.id}/pdf")
        assert response.status_code == expected[name], (name, response.text)
    assert "embargo" in client.get(f"/api/v1/memoires/{memories['embargoed'].id}/pdf").json()["detail"]["message"]

    denied = session.scalars(select(AuditLog).where(AuditLog.action == "document.read_denied")).all()
    assert {entry.details["reason"] for entry in denied} == {"not_published", "confidential", "embargoed"}

    # Le personnel habilité relit tout (revue), et la lecture restreinte est tracée.
    login(client, "agent@mnemia.org")
    for memory in memories.values():
        assert client.get(f"/api/v1/memoires/{memory.id}/pdf").status_code == 200
    assert session.scalars(select(AuditLog).where(AuditLog.action == "document.read_restricted")).first()


def test_replacement_keeps_the_previous_version_archived(client, session, accounts, settings):
    memory = make_memory(session)
    staff = login(client, "agent@mnemia.org")
    first = upload_pdf(client, staff, memory.id, content=make_pdf("v1")).json()["document"]

    new_content = make_pdf("v2")
    replaced = client.put(
        f"/api/v1/admin/memories/{memory.id}/pdf",
        headers=staff,
        data={"reason": "Version corrigée après soutenance"},
        files={"file": ("memoire-v2.pdf", new_content, "application/pdf")},
    )
    assert replaced.status_code == 200, replaced.text
    assert replaced.json()["version"] == 2
    assert replaced.json()["replaces_id"] == first["id"]

    identical = client.put(
        f"/api/v1/admin/memories/{memory.id}/pdf", headers=staff,
        files={"file": ("same.pdf", new_content, "application/pdf")},
    )
    assert identical.status_code == 409
    assert len(stored_files(settings)) == 2  # v1 conservée, doublon refusé non stocké

    history = client.get(f"/api/v1/admin/memories/{memory.id}/documents").json()
    assert [(d["version"], d["status"], d["is_current"]) for d in history] == [
        (2, "ready", True),
        (1, "archived", False),
    ]

    login(client, "etudiant@mnemia.org")
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").content == new_content
    assert session.scalars(select(AuditLog).where(AuditLog.action == "document.replace")).one()


def test_archive_is_reversible_only_by_an_administrator(client, session, accounts):
    memory = make_memory(session)
    staff = login(client, "agent@mnemia.org")
    document_id = upload_pdf(client, staff, memory.id).json()["document"]["id"]

    archived = client.post(f"/api/v1/admin/documents/{document_id}/archive", headers=staff,
                           json={"reason": "Doublon"})
    assert archived.status_code == 200 and archived.json()["status"] == "archived"

    login(client, "etudiant@mnemia.org")
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").json()["detail"]["code"] == "pdf_not_available"

    staff = login(client, "agent@mnemia.org")
    assert client.post(f"/api/v1/admin/documents/{document_id}/restore", headers=staff).status_code == 403

    admin = login(client, "administrateur@mnemia.org")
    restored = client.post(f"/api/v1/admin/documents/{document_id}/restore", headers=admin)
    assert restored.status_code == 200 and restored.json()["is_current"] is True

    login(client, "etudiant@mnemia.org")
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").status_code == 200


def test_altered_or_missing_files_are_never_served(client, session, accounts, settings):
    memory = make_memory(session)
    upload_pdf(client, login(client, "agent@mnemia.org"), memory.id)
    document = session.scalars(select(DocumentSource)).one()
    path = settings.storage_root / document.storage_key

    path.write_bytes(path.read_bytes().replace(b"v1", b"ZZ"))
    login(client, "etudiant@mnemia.org")
    tampered = client.get(f"/api/v1/memoires/{memory.id}/pdf")
    assert tampered.status_code == 500 and tampered.json()["detail"]["code"] == "integrity_error"
    assert b"%PDF" not in tampered.content

    path.unlink()
    missing = client.get(f"/api/v1/memoires/{memory.id}/pdf")
    assert missing.status_code == 404 and missing.json()["detail"]["code"] == "file_missing"
    assert session.scalars(
        select(AuditLog).where(AuditLog.action == "document.integrity_failure")
    ).all()


def test_reference_management_link_and_storage_check(client, session, accounts, settings):
    memory = make_memory(session, published=False)
    staff = login(client, "agent@mnemia.org")
    loose = upload_pdf(client, staff).json()["document"]  # importé sans fiche
    assert loose["memory_id"] is None

    linked = client.put(f"/api/v1/admin/documents/{loose['id']}/memory", headers=staff,
                        json={"memory_id": str(memory.id)})
    assert linked.status_code == 200 and linked.json()["is_current"] is True

    cover = client.post(
        "/api/v1/admin/documents", headers=staff,
        data={"kind": "cover_image", "memory_id": str(memory.id)},
        files={"file": ("garde.png", PNG_BYTES, "image/png")},
    )
    assert cover.status_code == 201
    cover_id = cover.json()["document"]["id"]
    image = client.get(f"/api/v1/admin/documents/{cover_id}/content")
    assert image.status_code == 200 and image.headers["content-type"] == "image/png"

    assert client.get("/api/v1/admin/storage/check").status_code == 403  # admin_staff ≠ administrateur

    login(client, "administrateur@mnemia.org")
    report = client.get("/api/v1/admin/storage/check?verify_hashes=true").json()
    assert report == {
        "healthy": True, "checked_documents": 2, "verified_hashes": True,
        "missing_files": [], "size_mismatches": [], "hash_mismatches": [], "orphan_files": 0,
    }

    orphan = settings.storage_root / "private" / "2026" / "01" / ("a" * 32)
    orphan.parent.mkdir(parents=True, exist_ok=True)
    orphan.write_bytes(b"perdu")
    only_orphan = client.get("/api/v1/admin/storage/check").json()
    assert only_orphan["healthy"] is False and only_orphan["orphan_files"] == 1
    (settings.storage_root / session.get(DocumentSource, UUID(loose["id"])).storage_key).unlink()
    report = client.get("/api/v1/admin/storage/check").json()
    assert report["healthy"] is False
    assert report["missing_files"] == [loose["id"]]
    assert report["orphan_files"] == 1


# ------------------------------------------------- corrections après relecture (PR #74)
def test_embargo_end_day_still_blocks_the_pdf(app, client, session, accounts):
    """D3 : le jour de embargo_until, encore sous embargo ; lisible le lendemain (comme la recherche)."""
    from backend.api.routers.memories import get_today

    end = date(2026, 6, 1)
    memory = make_memory(session, access=AccessLevel.EMBARGOED, embargo_until=end)
    upload_pdf(client, login(client, "agent@mnemia.org"), memory.id)
    login(client, "etudiant@mnemia.org")

    app.dependency_overrides[get_today] = lambda: end
    on_end_day = client.get(f"/api/v1/memoires/{memory.id}/pdf")
    assert on_end_day.status_code == 403
    assert on_end_day.json()["detail"]["code"] == "access_embargoed"

    app.dependency_overrides[get_today] = lambda: end + timedelta(days=1)
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").status_code == 200


def test_staff_review_of_a_restricted_document_is_audited(client, session, accounts):
    memory = make_memory(session, access=AccessLevel.CONFIDENTIAL)
    staff = login(client, "agent@mnemia.org")
    document_id = upload_pdf(client, staff, memory.id).json()["document"]["id"]

    assert client.get(f"/api/v1/admin/documents/{document_id}/content").status_code == 200
    entry = session.scalars(
        select(AuditLog).where(AuditLog.action == "document.read_restricted")
    ).one()
    assert entry.target_id == document_id and entry.details["access_level"] == "confidential"


def test_restoration_keeps_the_history_and_refuses_an_unusable_file(client, session, accounts, settings):
    memory = make_memory(session)
    staff = login(client, "agent@mnemia.org")
    v1 = upload_pdf(client, staff, memory.id, content=make_pdf("v1")).json()["document"]
    v2 = client.put(
        f"/api/v1/admin/memories/{memory.id}/pdf", headers=staff,
        files={"file": ("v2.pdf", make_pdf("v2"), "application/pdf")},
    ).json()

    admin = login(client, "administrateur@mnemia.org")
    restored = client.post(f"/api/v1/admin/documents/{v1['id']}/restore", headers=admin)
    assert restored.status_code == 200, restored.text
    # L'historique n'est pas réécrit : v1 garde son numéro et n'a pas de prédécesseur.
    assert restored.json()["version"] == 1 and restored.json()["replaces_id"] is None
    assert restored.json()["is_current"] is True
    history = client.get(f"/api/v1/admin/memories/{memory.id}/documents").json()
    assert [(d["version"], d["status"], d["replaces_id"]) for d in history] == [
        (2, "archived", v1["id"]),
        (1, "ready", None),
    ]
    login(client, "etudiant@mnemia.org")
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").content == make_pdf("v1")

    # Fichier de v2 perdu : la restauration est refusée et v1 reste servie.
    (settings.storage_root / session.get(DocumentSource, UUID(v2["id"])).storage_key).unlink()
    admin = login(client, "administrateur@mnemia.org")
    refused = client.post(f"/api/v1/admin/documents/{v2['id']}/restore", headers=admin)
    assert refused.status_code == 409 and refused.json()["detail"]["code"] == "restore_file_unusable"
    login(client, "etudiant@mnemia.org")
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").content == make_pdf("v1")


def test_restoring_an_unprocessed_document_does_not_mark_it_ready(client, session, accounts):
    memory = make_memory(session)
    staff = login(client, "agent@mnemia.org")
    loose = upload_pdf(client, staff).json()["document"]  # en attente de l'import
    client.put(f"/api/v1/admin/documents/{loose['id']}/memory", headers=staff,
               json={"memory_id": str(memory.id)})
    client.post(f"/api/v1/admin/documents/{loose['id']}/archive", headers=staff, json={})

    admin = login(client, "administrateur@mnemia.org")
    restored = client.post(f"/api/v1/admin/documents/{loose['id']}/restore", headers=admin)
    assert restored.status_code == 200 and restored.json()["status"] == "received"
    login(client, "etudiant@mnemia.org")
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf").json()["detail"]["code"] == "pdf_not_available"


def test_oversized_upload_is_cut_while_reading_the_request(client, session, accounts, settings):
    from backend.api.routers.documents import MAX_UPLOAD_BODY_BYTES

    staff = login(client, "agent@mnemia.org")
    response = upload_pdf(client, staff, content=b"%PDF-" + b"0" * MAX_UPLOAD_BODY_BYTES)
    assert response.status_code == 413
    assert stored_files(settings) == []


def test_images_with_a_pdf_marker_and_huge_ranges_are_handled():
    from backend.api.file_responses import RangeNotSatisfiable, parse_range
    from backend.domain.file_types import sniff_media_type

    png_with_text = b"\x89PNG\r\n\x1a\n" + b"tEXtComment %PDF-1.4" + b"\x00" * 32
    assert sniff_media_type(png_with_text) == "image/png"

    huge = "9" * 5000  # int() refuse plus de 4 300 chiffres
    assert parse_range(f"bytes=0-{huge}", 100) == (0, 99)
    assert parse_range(f"bytes=-{huge}", 100) == (0, 99)
    with pytest.raises(RangeNotSatisfiable):
        parse_range(f"bytes={huge}-", 100)


def test_files_are_kept_when_the_commit_outcome_is_unknown(tmp_path):
    from sqlalchemy.exc import IntegrityError, OperationalError

    from backend.services.documents import _commit_or_discard

    class FailingSession:
        def __init__(self, error):
            self.error = error

        def commit(self):
            raise self.error

        def rollback(self):
            pass

    storage = LocalPrivateStorage(tmp_path)
    for error, kept in (
        (OperationalError("COMMIT", {}, Exception("connexion perdue")), True),
        (IntegrityError("COMMIT", {}, Exception("contrainte")), False),
    ):
        stored = storage.save(BytesIO(make_pdf()), max_bytes=10_000)
        document = DocumentSource(storage_key=stored.key)
        with pytest.raises(type(error)):
            _commit_or_discard(FailingSession(error), storage, document)
        assert storage.exists(stored.key) is kept
