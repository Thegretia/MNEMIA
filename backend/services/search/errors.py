"""Erreurs métier de la recherche, traduites en réponses HTTP par le routeur."""

from __future__ import annotations


class SearchError(Exception):
    """Base class: ``code`` is machine-readable, ``message`` is shown to the user (français)."""

    code = "search_error"
    status_code = 422

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class BadQuery(SearchError):
    code = "bad_query"
    status_code = 422


class BadFilter(SearchError):
    code = "bad_filter"
    status_code = 422


class ForbiddenFilter(SearchError):
    code = "forbidden_filter"
    status_code = 403

    def __init__(self, message: str, filters: tuple[str, ...] = ()) -> None:
        super().__init__(message)
        self.filters = filters
