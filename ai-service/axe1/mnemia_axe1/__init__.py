"""Point d'entrée de l'axe 1 pour le backend.

    from mnemia_axe1 import TechnicalError, get_service

    result = get_service().process(content, filename="memoire.pdf", identifier=job.id)

``result`` est un dictionnaire dont les clés suivent les tables du backend (``ProcessingJob``, ``ExtractionResult``,
``create_memory``). Mode d'emploi : ``docs/integration_backend.md``."""

import logging

from commun import journalisation

# Une bibliothèque ne règle pas les journaux de l'application qui l'appelle.
journalisation.REGLER_RACINE = False
# Au niveau DEBUG, pdfminer écrit le texte des pages, donc des noms, dans les journaux.
logging.getLogger("pdfminer").setLevel(logging.INFO)

from mnemia_axe1.resultat import CONTRACT_VERSION, DocumentError, TechnicalError  # noqa: E402
from mnemia_axe1.service import ServiceAxe1, get_service  # noqa: E402

__all__ = ["CONTRACT_VERSION", "DocumentError", "ServiceAxe1", "TechnicalError", "get_service"]
