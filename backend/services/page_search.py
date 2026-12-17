from __future__ import annotations

import re
import subprocess
import tempfile
import unicodedata
from dataclasses import dataclass
from pathlib import Path


class PageUnreadableError(Exception):
    """The uploaded page contains too little readable text to search reliably."""


class OcrUnavailableError(Exception):
    """The host OCR utilities are not installed or failed to process the page."""


@dataclass(frozen=True)
class PageSearchHit:
    memory_id: object
    score: float


def _run(command: list[str], *, timeout: int = 20) -> subprocess.CompletedProcess[str]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
    except (FileNotFoundError, subprocess.TimeoutExpired) as exc:
        raise OcrUnavailableError from exc
    if result.returncode != 0:
        raise OcrUnavailableError
    return result


def _is_pdf(payload: bytes) -> bool:
    return payload.startswith(b"%PDF-")


def _image_format(payload: bytes) -> str | None:
    if payload.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if payload.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if len(payload) >= 12 and payload[:4] == b"RIFF" and payload[8:12] == b"WEBP":
        return ".webp"
    return None


def extract_page_text(payload: bytes) -> str:
    """Extract searchable text without persisting the uploaded page."""
    image_extension = _image_format(payload)
    if not _is_pdf(payload) and image_extension is None:
        raise ValueError("unsupported_file")

    with tempfile.TemporaryDirectory(prefix="mnemia-page-") as temporary_directory:
        temporary_path = Path(temporary_directory)
        if _is_pdf(payload):
            input_path = temporary_path / "page.pdf"
            input_path.write_bytes(payload)
            info = _run(["pdfinfo", str(input_path)], timeout=10).stdout
            page_count = re.search(r"(?m)^Pages:\s+(\d+)\s*$", info)
            if page_count is None or int(page_count.group(1)) != 1:
                raise ValueError("one_page_pdf_required")

            extracted = _run(["pdftotext", "-f", "1", "-l", "1", "-enc", "UTF-8", str(input_path), "-"]).stdout
            if len(search_tokens(extracted)) >= 4:
                return extracted

            image_prefix = temporary_path / "rendered"
            _run(["pdftoppm", "-f", "1", "-l", "1", "-singlefile", "-r", "180", "-png", str(input_path), str(image_prefix)])
            image_path = image_prefix.with_suffix(".png")
        else:
            image_path = temporary_path / f"page{image_extension}"
            image_path.write_bytes(payload)

        return _run(["tesseract", str(image_path), "stdout", "-l", "fra+eng", "--psm", "6"], timeout=30).stdout


def search_tokens(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    plain = "".join(character for character in normalized if not unicodedata.combining(character))
    return [token for token in re.findall(r"[a-z0-9]{3,}", plain) if not token.isdigit()]


def rank_passages(query: str, passages: list[tuple[object, str]]) -> list[PageSearchHit]:
    query_tokens = set(search_tokens(query))
    if len(query_tokens) < 4:
        raise PageUnreadableError

    best_scores: dict[object, float] = {}
    for memory_id, passage in passages:
        passage_tokens = set(search_tokens(passage))
        if not passage_tokens:
            continue
        overlap = len(query_tokens & passage_tokens)
        if overlap < 3:
            continue
        coverage = overlap / len(query_tokens)
        precision = overlap / len(passage_tokens)
        score = (0.7 * coverage) + (0.3 * precision)
        if score > best_scores.get(memory_id, 0):
            best_scores[memory_id] = score

    return [
        PageSearchHit(memory_id=memory_id, score=score)
        for memory_id, score in sorted(best_scores.items(), key=lambda item: item[1], reverse=True)
        if score >= 0.12
    ]
