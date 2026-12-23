"""Garde-fous communs aux appels à Tesseract (contre-audit, MED-18).

* ``DELAI_SECONDES`` : sans ``timeout=``, une page qui fait boucler Tesseract bloque le worker pour toujours.
* ``fils_limites()`` : Tesseract lance ses propres fils ; on les limite à un pour paralléliser par processus.
  La variable d'environnement est globale au processus : un compteur sous verrou évite que deux appels
  simultanés (fils d'un même processus) se la retirent l'un à l'autre. Elle n'est posée que le temps de l'appel
  (posée à l'import, elle bloquait l'entraînement PyTorch qui importe OpenMP après ce module).
"""

from __future__ import annotations

import os
import threading
from collections.abc import Iterator
from contextlib import contextmanager

DELAI_SECONDES = 30

_verrou = threading.Lock()
_utilisateurs = 0
_pose_par_nous = False


@contextmanager
def fils_limites() -> Iterator[None]:
    global _utilisateurs, _pose_par_nous
    with _verrou:
        if _utilisateurs == 0:
            _pose_par_nous = "OMP_THREAD_LIMIT" not in os.environ
            if _pose_par_nous:
                os.environ["OMP_THREAD_LIMIT"] = "1"
        _utilisateurs += 1
    try:
        yield
    finally:
        with _verrou:
            _utilisateurs -= 1
            if _utilisateurs == 0 and _pose_par_nous:
                os.environ.pop("OMP_THREAD_LIMIT", None)
                _pose_par_nous = False
