"""Paramètres de recherche : réception en chaînes brutes, validation dans le code.

Les paramètres arrivent sous forme de chaînes pour que les erreurs aient le format
``{"detail": {"code", "message"}}`` attendu par le client, et non le 422 par défaut de FastAPI.
Un paramètre vide ou ne contenant que des espaces est traité comme absent.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date

from backend.domain.enums import AccessLevel, PublicationStatus
from backend.domain.search_vocabulary import MAX_QUERY_CHARS, MIN_YEAR
from backend.domain.text import normalize_text
from backend.services.search.errors import BadFilter

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100
MAX_PAGE_DIGITS = 9

STATUS_BY_API: dict[str, PublicationStatus] = {
    "a_verifier": PublicationStatus.NEEDS_REVIEW,
    "publie": PublicationStatus.PUBLISHED,
    "depublie": PublicationStatus.UNPUBLISHED,
    "archive": PublicationStatus.ARCHIVED,
}
API_BY_STATUS = {status: label for label, status in STATUS_BY_API.items()}

ACCESS_BY_API: dict[str, AccessLevel] = {
    "normal": AccessLevel.NORMAL,
    "confidentiel": AccessLevel.CONFIDENTIAL,
    "embargo": AccessLevel.EMBARGOED,
}
API_BY_ACCESS = {access: label for label, access in ACCESS_BY_API.items()}


@dataclass(frozen=True)
class SearchRequest:
    """Raw query-string values, exactly as received."""

    q: str | None = None
    theme: str | None = None
    auteur: str | None = None
    encadrant: str | None = None
    annee: str | None = None
    filiere: str | None = None
    statut: str | None = None
    acces: str | None = None
    page: str | None = None
    page_size: str | None = None


@dataclass(frozen=True)
class SearchFilters:
    """Validated request. Theme and person names are stored normalized; ``None`` means absent."""

    q: str
    theme: str | None
    author: str | None
    supervisor: str | None
    year: int | None
    program_code: str | None
    status: PublicationStatus | None
    access: AccessLevel | None
    page: int
    page_size: int


def present(value: str | None) -> bool:
    return value is not None and value.strip() != ""


def _text(name: str, value: str | None) -> str | None:
    if not present(value):
        return None
    cleaned = value.strip()
    if len(cleaned) > MAX_QUERY_CHARS:
        raise BadFilter(f"Le paramètre « {name} » est limité à {MAX_QUERY_CHARS} caractères.")
    return cleaned


def _normalized_text(name: str, value: str | None) -> str | None:
    """Like ``_text`` but returns the normalized form; refuses a value with no usable word.

    Silently ignoring such a filter would widen the results instead of narrowing them.
    """
    cleaned = _text(name, value)
    if cleaned is None:
        return None
    normalized = normalize_text(cleaned)
    if not normalized:
        raise BadFilter(f"Le paramètre « {name} » ne contient aucun mot exploitable.")
    return normalized


def _integer(name: str, value: str | None, *, minimum: int, maximum: int | None, digits: int) -> int | None:
    if not present(value):
        return None
    cleaned = value.strip()
    if not re.fullmatch(rf"\d{{1,{digits}}}", cleaned):
        raise BadFilter(f"Le paramètre « {name} » doit être un entier positif.")
    number = int(cleaned)
    if number < minimum or (maximum is not None and number > maximum):
        bounds = f"au moins {minimum}" if maximum is None else f"entre {minimum} et {maximum}"
        raise BadFilter(f"Le paramètre « {name} » doit être {bounds}.")
    return number


def _choice(name: str, value: str | None, options: Mapping[str, object]):
    if not present(value):
        return None
    key = value.strip().casefold()
    if key not in options:
        allowed = ", ".join(options)
        raise BadFilter(f"Le paramètre « {name} » doit valoir l'une de ces valeurs : {allowed}.")
    return options[key]


def parse_request(
    request: SearchRequest, program_codes: Mapping[str, str], today: date
) -> SearchFilters:
    """Validate ``request``. ``program_codes`` maps casefolded code → stored code."""
    year = _integer("annee", request.annee, minimum=MIN_YEAR, maximum=today.year + 1, digits=6)

    program_code: str | None = None
    if present(request.filiere):
        program_code = program_codes.get(request.filiere.strip().casefold())
        if program_code is None:
            raise BadFilter("La filière demandée n'existe pas.")

    author = _normalized_text("auteur", request.auteur)
    supervisor = _normalized_text("encadrant", request.encadrant)
    theme = _normalized_text("theme", request.theme)
    page = _integer("page", request.page, minimum=1, maximum=None, digits=MAX_PAGE_DIGITS)
    page_size = _integer(
        "page_size", request.page_size, minimum=1, maximum=MAX_PAGE_SIZE, digits=MAX_PAGE_DIGITS
    )
    return SearchFilters(
        q=(request.q or "").strip(),
        theme=theme,
        author=author,
        supervisor=supervisor,
        year=year,
        program_code=program_code,
        status=_choice("statut", request.statut, STATUS_BY_API),
        access=_choice("acces", request.acces, ACCESS_BY_API),
        page=page or 1,
        page_size=page_size or DEFAULT_PAGE_SIZE,
    )
