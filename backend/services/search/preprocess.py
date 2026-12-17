"""Prétraitement de la requête : une phrase libre devient mots-clés pondérés et critères.

Fonction pure : ni base de données, ni réseau, ni horloge (``today`` est injecté).
Ordre : normaliser → extraire les critères → retirer mots vides et bruit → pondérer →
dédoublonner.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from backend.domain.search_vocabulary import (
    AUTHOR_TRIGGERS,
    MAX_KEYWORDS,
    MAX_QUERY_CHARS,
    MIN_YEAR,
    NAME_MAX_WORDS,
    NOISE_WORDS,
    PROGRAM_KEYWORD,
    STOP_WORDS,
    SUPERVISOR_TRIGGERS,
    TITLE_WORDS,
    keyword_weight,
)
from backend.domain.text import normalize_text
from backend.services.search.errors import BadQuery

_YEAR = re.compile(r"^\d{4}$")


@dataclass(frozen=True)
class Keyword:
    text: str
    weight: float


@dataclass(frozen=True)
class ProgramRef:
    """Filière active, telle que le prétraitement a besoin de la connaître."""

    code: str
    name: str


@dataclass(frozen=True)
class PreparedQuery:
    keywords: tuple[Keyword, ...] = ()
    years: tuple[int, ...] = ()
    program_codes: tuple[str, ...] = ()
    authors: tuple[str, ...] = ()
    supervisors: tuple[str, ...] = ()
    ignored: tuple[str, ...] = ()


def _find(tokens: Sequence[str], consumed: list[bool], sequence: Sequence[str]) -> Iterable[int]:
    size = len(sequence)
    for start in range(len(tokens) - size + 1):
        window = range(start, start + size)
        if list(tokens[start : start + size]) == list(sequence) and not any(consumed[i] for i in window):
            yield start


def _extract_programs(
    tokens: list[str], consumed: list[bool], programs: Sequence[ProgramRef]
) -> list[str]:
    candidates: list[tuple[tuple[str, ...], str, bool]] = []
    for program in programs:
        for raw, is_code in ((program.name, False), (program.code, True)):
            words = tuple(normalize_text(raw).split())
            if words:
                candidates.append((words, program.code, is_code))
    candidates.sort(key=lambda item: len(item[0]), reverse=True)

    found: list[str] = []
    for words, code, is_code in candidates:
        for start in _find(tokens, consumed, words):
            short_code = is_code and len(words) == 1 and len(words[0]) <= 2
            if short_code and (start == 0 or tokens[start - 1] != PROGRAM_KEYWORD):
                continue
            for index in range(start, start + len(words)):
                consumed[index] = True
            if code not in found:
                found.append(code)
    return found


def _extract_years(tokens: list[str], consumed: list[bool], today: date) -> list[int]:
    years: list[int] = []
    for index, token in enumerate(tokens):
        if consumed[index] or not _YEAR.match(token):
            continue
        year = int(token)
        if MIN_YEAR <= year <= today.year + 1:
            consumed[index] = True
            if year not in years:
                years.append(year)
    return years


def _trigger_at(
    tokens: Sequence[str], consumed: Sequence[bool], index: int, triggers: Sequence[tuple[str, ...]]
) -> int:
    """Length of the longest trigger starting at ``index``, or 0."""
    best = 0
    for trigger in triggers:
        size = len(trigger)
        window = range(index, index + size)
        if (
            size > best
            and index + size <= len(tokens)
            and tuple(tokens[index : index + size]) == trigger
            and not any(consumed[i] for i in window)
        ):
            best = size
    return best


def _extract_people(
    tokens: list[str], consumed: list[bool]
) -> tuple[list[str], list[str]]:
    all_triggers = SUPERVISOR_TRIGGERS + AUTHOR_TRIGGERS
    authors: list[str] = []
    supervisors: list[str] = []
    index = 0
    while index < len(tokens):
        if consumed[index]:
            index += 1
            continue
        supervisor_size = _trigger_at(tokens, consumed, index, SUPERVISOR_TRIGGERS)
        author_size = _trigger_at(tokens, consumed, index, AUTHOR_TRIGGERS)
        size = max(supervisor_size, author_size)
        if not size:
            index += 1
            continue
        target = supervisors if supervisor_size >= author_size else authors
        for position in range(index, index + size):
            consumed[position] = True
        cursor = index + size
        words: list[str] = []
        while cursor < len(tokens) and len(words) < NAME_MAX_WORDS:
            token = tokens[cursor]
            if consumed[cursor] or token in STOP_WORDS or token in NOISE_WORDS:
                break
            if _trigger_at(tokens, consumed, cursor, all_triggers):
                break
            consumed[cursor] = True
            if token not in TITLE_WORDS:
                words.append(token)
            cursor += 1
        name = " ".join(words)
        if name and name not in target:
            target.append(name)
        index = cursor
    return authors, supervisors


def prepare_query(text: str, programs: Sequence[ProgramRef], today: date) -> PreparedQuery:
    """Turn a free-text query into keywords, hard filters and ignored words.

    Raises ``BadQuery`` when the text is longer than ``MAX_QUERY_CHARS`` characters.
    """
    raw = text.strip()
    if len(raw) > MAX_QUERY_CHARS:
        raise BadQuery(f"La recherche est limitée à {MAX_QUERY_CHARS} caractères.")

    tokens = normalize_text(raw).split()
    consumed = [False] * len(tokens)

    program_codes = _extract_programs(tokens, consumed, programs)
    years = _extract_years(tokens, consumed, today)
    authors, supervisors = _extract_people(tokens, consumed)

    candidates: dict[str, float] = {}
    ignored: list[str] = []
    for index, token in enumerate(tokens):
        if consumed[index] or token in STOP_WORDS:
            continue
        if token in NOISE_WORDS:
            ignored.append(token)
            continue
        weight = keyword_weight(token)
        candidates[token] = max(weight, candidates.get(token, 0.0))

    # Au-delà de MAX_KEYWORDS : on garde les mots les plus pesants (à poids égal, les premiers).
    ordered = list(candidates.items())
    if len(ordered) > MAX_KEYWORDS:
        ranked = sorted(range(len(ordered)), key=lambda i: (-ordered[i][1], i))
        kept = set(ranked[:MAX_KEYWORDS])
        ignored.extend(word for i, (word, _) in enumerate(ordered) if i not in kept)
        ordered = [item for i, item in enumerate(ordered) if i in kept]

    return PreparedQuery(
        keywords=tuple(Keyword(word, weight) for word, weight in ordered),
        years=tuple(years),
        program_codes=tuple(program_codes),
        authors=tuple(authors),
        supervisors=tuple(supervisors),
        ignored=tuple(ignored),
    )
