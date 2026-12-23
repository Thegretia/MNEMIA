"""MED-9 : GET /memoires/{id}/pdf diffuse par blocs et gère un fichier vide."""

from pathlib import Path

import pytest

from backend.api.routers.memories import _parse_byte_range  # noqa: F401  (le module se charge sans erreur)
from backend.db.models.ingestion import DocumentSource
from backend.storage import private
from backend.tests.search_factories import TEST_PASSWORD, make_memory, make_user


@pytest.fixture
def reader(session, client, settings, tmp_path):
    settings.storage_root = tmp_path / "docs"
    settings.storage_backend = "filesystem"
    user = make_user(session, ("student",))
    uploader = make_user(session, ("admin_staff",))
    session.commit()
    client.post("/api/v1/auth/login", json={"email": user.email, "password": TEST_PASSWORD})
    return uploader


def stored_pdf(session, settings, uploader, content: bytes):
    memory = make_memory(session, theme="Un mémoire", pdf=True, uploader=uploader)
    document = session.query(DocumentSource).filter_by(memory_id=memory.id).one()
    private.save_private_file(settings.storage_root, document.storage_key, content, settings)
    return memory


def test_pdf_is_streamed_in_blocks_and_ranges_work(client, session, settings, reader, monkeypatch):
    content = bytes(range(256)) * 20  # 5 120 octets
    memory = stored_pdf(session, settings, reader, content)
    monkeypatch.setattr(private, "STREAM_CHUNK_BYTES", 1000)
    blocks = list(private.iter_private_file_range(settings.storage_root, _key(session, memory), 0, len(content) - 1, settings, chunk_size=1000))
    assert max(len(b) for b in blocks) <= 1000 and b"".join(blocks) == content

    full = client.get(f"/api/v1/memoires/{memory.id}/pdf")
    assert full.status_code == 200 and full.content == content
    assert full.headers["content-length"] == str(len(content)) and full.headers["accept-ranges"] == "bytes"

    part = client.get(f"/api/v1/memoires/{memory.id}/pdf", headers={"Range": "bytes=10-19"})
    assert part.status_code == 206 and part.content == content[10:20]
    assert part.headers["content-range"] == f"bytes 10-19/{len(content)}"


def test_empty_pdf_does_not_crash(client, session, settings, reader):
    memory = stored_pdf(session, settings, reader, b"")
    response = client.get(f"/api/v1/memoires/{memory.id}/pdf")
    assert response.status_code == 200 and response.content == b"" and response.headers["content-length"] == "0"
    assert client.get(f"/api/v1/memoires/{memory.id}/pdf", headers={"Range": "bytes=0-5"}).status_code == 416


def _key(session, memory) -> str:
    return session.query(DocumentSource).filter_by(memory_id=memory.id).one().storage_key
