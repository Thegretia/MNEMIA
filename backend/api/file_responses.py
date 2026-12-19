"""Diffusion contrôlée d'un fichier privé : flux HTTP, requêtes partielles et en-têtes sûrs.

PDF.js lit les gros PDF par morceaux (en-tête ``Range``) : on répond ``206`` avec le
seul intervalle demandé, ce qui évite de transférer 50 Mo pour afficher une page.
"""

from __future__ import annotations

import re
from urllib.parse import quote

from fastapi import Response
from fastapi.responses import StreamingResponse

from backend.db.models.ingestion import DocumentSource
from backend.storage import PrivateStorage


_RANGE_PATTERN = re.compile(r"^bytes=(\d*)-(\d*)$")


class RangeNotSatisfiable(Exception):
    pass


def _bounded_int(digits: str) -> int:
    """Convertir sans risque : au-delà de 18 chiffres, la valeur dépasse tout fichier.

    Python refuse ``int()`` sur plus de 4 300 chiffres (ValueError → 500) : on borne avant.
    """
    digits = digits.lstrip("0") or "0"
    return int(digits) if len(digits) <= 18 else 10**18


def parse_range(header: str | None, size: int) -> tuple[int, int] | None:
    """Retourne (début, fin) inclus, None pour servir le fichier entier.

    Les plages multiples ou mal formées sont ignorées (réponse 200 complète), ce que
    permet la RFC 9110 ; une plage hors du fichier lève RangeNotSatisfiable (416).
    """
    if not header:
        return None
    match = _RANGE_PATTERN.fullmatch(header.strip())
    if match is None:
        return None
    first, last = match.groups()
    if first == "" and last == "":
        return None
    if first == "":
        suffix = _bounded_int(last)
        if suffix == 0:
            raise RangeNotSatisfiable
        return max(0, size - suffix), size - 1
    start = _bounded_int(first)
    if start >= size:
        raise RangeNotSatisfiable
    end = size - 1 if last == "" else min(_bounded_int(last), size - 1)
    if end < start:
        return None
    return start, end


def content_disposition(filename: str, *, download: bool) -> str:
    disposition = "attachment" if download else "inline"
    ascii_name = filename.encode("ascii", "ignore").decode("ascii")
    ascii_name = re.sub(r'[\\"\r\n;]', "_", ascii_name).strip() or "document"
    return f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename, safe='')}"


def private_file_response(
    storage: PrivateStorage,
    document: DocumentSource,
    *,
    range_header: str | None,
    download: bool = False,
) -> Response:
    size = document.size_bytes
    headers = {
        "Accept-Ranges": "bytes",
        "Content-Disposition": content_disposition(document.original_filename, download=download),
        # Le document ne doit pas rester dans un cache partagé ni être réinterprété.
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
        "Cross-Origin-Resource-Policy": "same-site",
    }
    try:
        byte_range = parse_range(range_header, size)
    except RangeNotSatisfiable:
        headers["Content-Range"] = f"bytes */{size}"
        return Response(status_code=416, headers=headers)

    if byte_range is None:
        start, end, status_code = 0, size - 1, 200
    else:
        start, end = byte_range
        status_code = 206
        headers["Content-Range"] = f"bytes {start}-{end}/{size}"
    headers["Content-Length"] = str(end - start + 1)
    return StreamingResponse(
        storage.iter_range(document.storage_key, start, end),
        status_code=status_code,
        media_type=document.media_type,
        headers=headers,
    )
