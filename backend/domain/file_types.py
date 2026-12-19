"""Contrôle des fichiers déposés : type réel, cohérence de l'extension et lisibilité minimale.

Règles pures (sans base ni réseau) appliquées avant tout stockage, conformément au
dossier de conception §13.2 : PDF, JPG et PNG uniquement, type déterminé à partir
du contenu et non de l'en-tête envoyé par le navigateur.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import PurePosixPath

from backend.domain.enums import DocumentKind


PDF_MEDIA_TYPE = "application/pdf"
PNG_MEDIA_TYPE = "image/png"
JPEG_MEDIA_TYPE = "image/jpeg"

# Extensions acceptées et type attendu pour chacune.
EXTENSION_MEDIA_TYPES: dict[str, str] = {
    ".pdf": PDF_MEDIA_TYPE,
    ".png": PNG_MEDIA_TYPE,
    ".jpg": JPEG_MEDIA_TYPE,
    ".jpeg": JPEG_MEDIA_TYPE,
}

# Types autorisés selon la nature du document stocké.
ALLOWED_MEDIA_TYPES_BY_KIND: dict[DocumentKind, frozenset[str]] = {
    DocumentKind.MEMORY_PDF: frozenset({PDF_MEDIA_TYPE}),
    DocumentKind.COVER_IMAGE: frozenset({PNG_MEDIA_TYPE, JPEG_MEDIA_TYPE, PDF_MEDIA_TYPE}),
    DocumentKind.SEARCH_PAGE: frozenset({PNG_MEDIA_TYPE, JPEG_MEDIA_TYPE, PDF_MEDIA_TYPE}),
}

HEAD_BYTES = 1024
TAIL_BYTES = 2048


class FileRejected(ValueError):
    """Fichier refusé avec un code stable et un message lisible par l'utilisateur."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class InspectedFile:
    media_type: str
    size_bytes: int
    safe_filename: str


def sniff_media_type(head: bytes) -> str | None:
    """Déterminer le type réel à partir des premiers octets (signature)."""
    # Signatures d'image ancrées d'abord : une image peut contenir « %PDF- » dans ses
    # métadonnées sans être un PDF.
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return PNG_MEDIA_TYPE
    if head.startswith(b"\xff\xd8\xff"):
        return JPEG_MEDIA_TYPE
    # Certains PDF ont quelques octets parasites avant l'en-tête : la norme tolère 1 Kio.
    if b"%PDF-" in head[:HEAD_BYTES]:
        return PDF_MEDIA_TYPE
    return None


def _looks_complete(media_type: str, tail: bytes) -> bool:
    """Vérification légère de lisibilité : le fichier n'est pas tronqué."""
    if media_type == PDF_MEDIA_TYPE:
        return b"%%EOF" in tail
    if media_type == PNG_MEDIA_TYPE:
        return b"IEND" in tail
    if media_type == JPEG_MEDIA_TYPE:
        return b"\xff\xd9" in tail
    return False


_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_filename(filename: str | None) -> str:
    """Garder seulement le nom (jamais un chemin), sans caractères de contrôle, 255 car. max."""
    raw = (filename or "").replace("\\", "/")
    name = PurePosixPath(raw).name
    name = unicodedata.normalize("NFC", _CONTROL_CHARS.sub("", name)).strip().strip(".")
    if not name:
        name = "document"
    if len(name) > 255:
        stem, dot, suffix = name.rpartition(".")
        if dot and len(suffix) <= 10:
            name = f"{stem[: 254 - len(suffix)]}.{suffix}"
        else:
            name = name[:255]
    return name


def inspect_upload(
    *,
    filename: str | None,
    head: bytes,
    tail: bytes,
    size_bytes: int,
    max_bytes: int,
    kind: DocumentKind,
) -> InspectedFile:
    """Appliquer toutes les règles de dépôt ; lève FileRejected au premier écart."""
    safe_name = sanitize_filename(filename)
    if size_bytes <= 0:
        raise FileRejected("empty_file", "Le fichier est vide.")
    if size_bytes > max_bytes:
        limit_mb = max_bytes // (1024 * 1024)
        raise FileRejected(
            "file_too_large", f"Le fichier dépasse la taille maximale autorisée ({limit_mb} Mo)."
        )

    extension = PurePosixPath(safe_name).suffix.casefold()
    expected_from_extension = EXTENSION_MEDIA_TYPES.get(extension)
    if expected_from_extension is None:
        raise FileRejected(
            "unsupported_extension", "Type de fichier interdit : seuls PDF, JPG et PNG sont acceptés."
        )

    media_type = sniff_media_type(head)
    if media_type is None:
        raise FileRejected(
            "unsupported_content", "Le contenu du fichier n’est ni un PDF, ni une image JPG/PNG."
        )
    if media_type != expected_from_extension:
        raise FileRejected(
            "extension_mismatch", "L’extension du fichier ne correspond pas à son contenu réel."
        )
    if media_type not in ALLOWED_MEDIA_TYPES_BY_KIND[kind]:
        raise FileRejected(
            "type_not_allowed_for_kind", "Ce type de fichier n’est pas accepté pour ce document."
        )
    if not _looks_complete(media_type, tail):
        raise FileRejected("unreadable_file", "Le fichier semble tronqué ou illisible.")

    return InspectedFile(media_type=media_type, size_bytes=size_bytes, safe_filename=safe_name)
