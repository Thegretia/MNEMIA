"""Délai maximal d'un traitement, contrôlé avant chaque lecture OCR.

Hors service, aucun délai n'est posé et rien ne change. Dans un worker, ``limiter(secondes)`` borne tout ce qui est
exécuté dans son bloc : Tesseract reçoit le temps restant et ``verifier()`` arrête la chaîne une fois le délai passé.
Le contrôle est coopératif : un calcul qui n'appelle pas l'OCR n'est pas interrompu, d'où la limite dure du worker."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

_echeance: ContextVar[float | None] = ContextVar("echeance_axe1", default=None)
# pytesseract signale son propre délai par une RuntimeError portant ce texte.
MESSAGE_TESSERACT = "Tesseract process timeout"


class DelaiDepasse(Exception):
    """Le document demande plus de temps que le délai accordé : le relancer donnerait le même résultat."""


@contextmanager
def limiter(secondes: float | None) -> Iterator[None]:
    jeton = _echeance.set(None if secondes is None else time.monotonic() + secondes)
    try:
        yield
    finally:
        _echeance.reset(jeton)


def restant() -> float:
    """Secondes restantes, 0 sans délai (0 veut dire « sans limite » pour pytesseract) ; lève ``DelaiDepasse``."""
    echeance = _echeance.get()
    if echeance is None:
        return 0
    reste = echeance - time.monotonic()
    if reste <= 0:
        raise DelaiDepasse("délai de traitement dépassé")
    return reste


@contextmanager
def lecture_bornee() -> Iterator[float]:
    """Donne le ``timeout`` à passer à pytesseract et traduit son dépassement en ``DelaiDepasse``."""
    reste = restant()
    try:
        yield reste
    except RuntimeError as erreur:
        if reste and MESSAGE_TESSERACT in str(erreur):
            raise DelaiDepasse("délai de traitement dépassé pendant l'OCR") from erreur
        raise
