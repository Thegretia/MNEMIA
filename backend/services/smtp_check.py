"""Send one explicit test message through the configured SMTP transport.

Run with ``python -m backend.services.smtp_check recipient@example.org`` after
configuring ``MAIL_BACKEND=smtp`` and the SMTP environment variables.
"""

from __future__ import annotations

import argparse
import sys

from backend.core.config import get_settings
from backend.services.email import OutgoingEmail, SmtpMailer


def main() -> int:
    parser = argparse.ArgumentParser(description="Vérifie l’envoi SMTP MNEMIA.")
    parser.add_argument("recipient", help="Adresse qui recevra le message de test.")
    args = parser.parse_args()
    settings = get_settings()
    if settings.mail_backend != "smtp":
        parser.error("MAIL_BACKEND doit valoir smtp pour cette vérification.")
    try:
        SmtpMailer(settings).send(
            OutgoingEmail(
                to=args.recipient,
                subject="MNEMIA — Vérification de l’envoi SMTP",
                body=(
                    "Ce message confirme que MNEMIA a pu se connecter au serveur SMTP "
                    "et lui remettre un e-mail."
                ),
            )
        )
    except Exception as error:  # noqa: BLE001 - afficher l’échec de transport au développeur
        print(f"Échec SMTP ({type(error).__name__}) : {error}", file=sys.stderr)
        return 1
    print(f"SMTP OK : message de test remis à {args.recipient}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
