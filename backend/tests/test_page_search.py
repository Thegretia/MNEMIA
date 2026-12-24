from datetime import date
from io import BytesIO
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from PIL import Image
from pypdf import PdfWriter
from sqlalchemy import select

from backend.db.models.catalog import Memory
from backend.domain.enums import AccessLevel
from backend.api.routers import recherche_page
from backend.services import lecture_page
from backend.services.memory_access import check_access, visible_filter
from backend.services.lecture_page import OCRIndisponible
from backend.tests.search_factories import make_memory, make_user
from pytesseract.pytesseract import TesseractNotFoundError

TODAY = date(2026, 12, 20)


def upload(filename: str, content: bytes):
    return SimpleNamespace(file=BytesIO(content), filename=filename)


def png_bytes() -> bytes:
    stream = BytesIO()
    Image.new("RGB", (80, 40), "white").save(stream, format="PNG")
    return stream.getvalue()


def pdf_bytes() -> bytes:
    stream = BytesIO()
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=400)
    writer.write(stream)
    return stream.getvalue()


def tiff_bytes() -> bytes:
    stream = BytesIO()
    Image.new("RGB", (40, 40), "white").save(stream, format="TIFF")
    return stream.getvalue()


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("couverture.png", png_bytes()),
        ("couverture.pdf", pdf_bytes()),
    ],
)
def test_page_search_accepts_image_and_pdf_and_calls_search_with_user(
    session, monkeypatch, filename, content
):
    from backend.services import recherche_page as search_service

    user = make_user(session, ("student",))
    memory = make_memory(session, "Architecture cloud scalable")
    monkeypatch.setattr(search_service, "local_today", lambda: TODAY)
    monkeypatch.setattr(
        recherche_page,
        "lire_page",
        lambda _content, _kind: {"texte": "Architecture cloud scalable", "annee": 2026},
    )

    response = recherche_page.recherche_par_page(user, session, upload(filename, content))

    assert response["fiche_lue"]["texte"] == "Architecture cloud scalable"
    assert [item["id"] for item in response["resultats"]] == [str(memory.id)]


@pytest.mark.parametrize(
    ("filename", "content"),
    [
        ("illisible.png", b"pas une image"),
        ("illisible.pdf", b"%PDF-not-a-real-pdf"),
    ],
)
def test_page_search_rejects_unreadable_files(session, filename, content):
    user = make_user(session, ("student",))

    with pytest.raises(HTTPException) as error:
        recherche_page.recherche_par_page(user, session, upload(filename, content))
    assert error.value.status_code == 422


def test_page_search_rejects_unsupported_image_format(session):
    user = make_user(session, ("student",))

    with pytest.raises(HTTPException) as error:
        recherche_page.recherche_par_page(user, session, upload("couverture.tiff", tiff_bytes()))
    assert error.value.status_code == 415


def test_page_search_returns_422_when_ocr_reads_no_text(session, monkeypatch):
    user = make_user(session, ("student",))
    monkeypatch.setattr(
        recherche_page, "lire_page", lambda _content, _kind: {"texte": "", "annee": None}
    )
    with pytest.raises(HTTPException) as error:
        recherche_page.recherche_par_page(user, session, upload("couverture.png", png_bytes()))
    assert error.value.status_code == 422
    assert "illisible" in error.value.detail.lower()


def test_page_search_reports_missing_or_failed_ocr_as_503(session, monkeypatch):
    user = make_user(session, ("student",))

    def fail_ocr(_content, _kind):
        raise OCRIndisponible("Tesseract indisponible pour ce test.")

    monkeypatch.setattr(recherche_page, "lire_page", fail_ocr)
    with pytest.raises(HTTPException) as error:
        recherche_page.recherche_par_page(user, session, upload("couverture.png", png_bytes()))
    assert error.value.status_code == 503
    assert "Tesseract" in error.value.detail


def test_tesseract_process_error_is_normalized(monkeypatch):
    def fail(*_args, **_kwargs):
        raise TesseractNotFoundError()

    monkeypatch.setattr(lecture_page.pytesseract, "image_to_string", fail)

    with pytest.raises(OCRIndisponible):
        lecture_page.lire_image(Image.new("RGB", (40, 40), "white"))


def test_cover_search_obeys_same_day_embargo_and_confidential_access(session, monkeypatch):
    from backend.services import recherche_page as search_service

    user = make_user(session, ("student",))
    normal = make_memory(session, "Architecture cloud normale")
    embargo_today = make_memory(
        session, "Architecture cloud embargo du jour", access=AccessLevel.EMBARGOED,
        embargo_until=TODAY,
    )
    embargo_expired = make_memory(
        session, "Architecture cloud embargo expiré", access=AccessLevel.EMBARGOED,
        embargo_until=date(2026, 12, 19),
    )
    confidential = make_memory(
        session, "Architecture cloud confidentielle", access=AccessLevel.CONFIDENTIAL
    )
    monkeypatch.setattr(search_service, "local_today", lambda: TODAY)
    monkeypatch.setattr(
        recherche_page,
        "lire_page",
        lambda _content, _kind: {"texte": "Architecture cloud", "annee": None},
    )

    response = recherche_page.recherche_par_page(
        user, session, upload("couverture.png", png_bytes())
    )

    ids = {item["id"] for item in response["resultats"]}
    assert ids == {str(normal.id), str(embargo_expired.id)}
    assert str(embargo_today.id) not in ids
    assert str(confidential.id) not in ids


def test_cover_search_matches_stored_author_and_returns_private_pdf_route(session):
    from backend.services.recherche_page import chercher

    student = make_user(session, ("student",))
    staff = make_user(session, ("admin_staff",))
    memory = make_memory(
        session,
        "Automatisation industrielle",
        authors=("Aline Nguemo",),
        supervisors=("Paul Mbarga",),
        year=2025,
        uploader=staff,
        pdf=True,
    )

    result = chercher(
        {"texte": "UNIVERSITE Automatisation industrielle Aline Nguemo", "annee": 2025},
        session,
        student,
        TODAY,
    )

    assert len(result) == 1
    assert result[0]["id"] == str(memory.id)
    assert "auteur" in result[0]["champs_correspondants"]
    assert result[0]["pdf_filename"] == "fictif.pdf"
    assert result[0]["pdf_url"] == f"/api/v1/memoires/{memory.id}/pdf"


def test_embargo_date_is_consistent_between_access_check_and_sql_filter(session):
    user = make_user(session, ("student",))
    embargo_today = make_memory(
        session, "Embargo du jour", access=AccessLevel.EMBARGOED, embargo_until=TODAY
    )
    embargo_expired = make_memory(
        session, "Embargo passé", access=AccessLevel.EMBARGOED,
        embargo_until=date(2026, 12, 19),
    )

    assert not check_access(user, embargo_today, TODAY).allowed
    assert check_access(user, embargo_expired, TODAY).allowed
    visible = set(
        session.scalars(select(Memory.id).where(visible_filter(user, TODAY))).all()
    )
    assert embargo_today.id not in visible
    assert embargo_expired.id in visible


def test_scanned_pdf_ocr_reads_at_most_three_images(monkeypatch):
    class FakeImage:
        def __init__(self, broken=False):
            self.broken = broken

        @property
        def image(self):
            if self.broken:
                raise ValueError("image embarquée corrompue")
            return Image.new("RGB", (40, 40), "white")

    class FakePage:
        images = [FakeImage(broken=True)] + [FakeImage() for _ in range(9)]

        def extract_text(self):
            return ""

    class FakeReader:
        def __init__(self, _stream):
            self.pages = [FakePage()]

    read = []
    monkeypatch.setattr(lecture_page, "PdfReader", FakeReader)
    monkeypatch.setattr(lecture_page, "lire_image", lambda image: read.append(image) or "texte")

    lecture_page.lire_page(b"%PDF-", "pdf")

    assert len(read) == 2  # 3 images examinées, dont une illisible ignorée
