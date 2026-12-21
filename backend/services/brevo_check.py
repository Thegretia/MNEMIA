"""Send one explicit test message with the configured Brevo REST transport.

Run ``python -m backend.services.brevo_check recipient@example.org`` after
configuring ``MAIL_BACKEND=brevo``, ``BREVO_API_KEY`` and a verified sender.
"""

from __future__ import annotations

import argparse
import sys

from backend.core.config import get_settings
from backend.services.email import BrevoMailer, OutgoingEmail


def main() -> int:
    parser = argparse.ArgumentParser(description="Vérifie l’envoi HTTPS MNEMIA avec Brevo.")
    parser.add_argument("recipient", help="Adresse qui recevra le message de test.")
    args = parser.parse_args()
    settings = get_settings()
    if settings.mail_backend != "brevo":
        parser.error("MAIL_BACKEND doit valoir brevo pour cette vérification.")
    try:
        BrevoMailer(settings).send(
            OutgoingEmail(
                to=args.recipient,
                subject="MNEMIA — Vérification de l’envoi Brevo",
                body=(
                    "Ce message confirme que MNEMIA a remis un e-mail transactionnel "
                    "à l’API HTTPS de Brevo."
                ),
            )
        )
    except Exception as error:  # noqa: BLE001 - afficher l’échec de transport au développeur
        print(f"Échec Brevo ({type(error).__name__}) : {error}", file=sys.stderr)
        return 1
    print(f"Brevo OK : message de test accepté pour {args.recipient}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
