"""Envoi des e-mails transactionnels (confirmation d’adresse, réinitialisation).

Le service de messagerie est un acteur externe : l’API ne doit jamais échouer
parce qu’il est lent ou indisponible. Les messages partent donc en tâche de fond
et une erreur d’envoi est journalisée sans être renvoyée au client.
"""

from __future__ import annotations

import json
import logging
import smtplib
import ssl
from dataclasses import dataclass
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Annotated, Protocol
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import Depends

from backend.core.config import Settings, get_settings


logger = logging.getLogger("mnemia.email")


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    body: str


class Mailer(Protocol):
    def send(self, message: OutgoingEmail) -> None: ...


class ConsoleMailer:
    """Développement : le message (et donc le lien) est écrit dans les journaux de l’API."""

    def send(self, message: OutgoingEmail) -> None:
        logger.warning(
            "E-mail (backend console) à %s — %s\n%s", message.to, message.subject, message.body
        )


class SmtpMailer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, message: OutgoingEmail) -> None:
        settings = self.settings
        email = EmailMessage()
        email["From"] = settings.mail_from
        email["To"] = message.to
        email["Subject"] = message.subject
        email.set_content(message.body)

        context = ssl.create_default_context()
        timeout = settings.smtp_timeout_seconds
        if settings.smtp_ssl:
            server: smtplib.SMTP = smtplib.SMTP_SSL(
                settings.smtp_host, settings.smtp_port, timeout=timeout, context=context
            )
        else:
            server = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=timeout)
        with server:
            if settings.smtp_starttls and not settings.smtp_ssl:
                server.starttls(context=context)
            if settings.smtp_username and settings.smtp_password:
                server.login(settings.smtp_username, settings.smtp_password.get_secret_value())
            server.send_message(email)


class BrevoMailer:
    """Send transactional email through Brevo's HTTPS REST API."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def send(self, message: OutgoingEmail) -> None:
        settings = self.settings
        if settings.brevo_api_key is None:
            raise RuntimeError("BREVO_API_KEY n’est pas configurée.")

        sender_name, sender_email = parseaddr(settings.mail_from)
        payload = {
            "sender": {"name": sender_name or "MNEMIA", "email": sender_email},
            "to": [{"email": message.to}],
            "subject": message.subject,
            "textContent": message.body,
        }
        request = Request(
            f"{settings.brevo_api_base_url.rstrip('/')}/smtp/email",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "accept": "application/json",
                "api-key": settings.brevo_api_key.get_secret_value(),
                "content-type": "application/json",
            },
            method="POST",
        )

        try:
            with urlopen(request, timeout=settings.brevo_timeout_seconds) as response:
                if not 200 <= response.status < 300:
                    raise RuntimeError(
                        f"Brevo API a renvoyé un statut HTTP inattendu ({response.status})."
                    )
        except HTTPError as error:
            detail = ""
            try:
                response_body = json.loads(error.read(4096).decode("utf-8"))
                detail = str(response_body.get("message") or response_body.get("code") or "")
            except (UnicodeDecodeError, json.JSONDecodeError, AttributeError):
                pass
            suffix = f" : {detail[:300]}" if detail else ""
            raise RuntimeError(
                f"Brevo API a refusé l’envoi (HTTP {error.code}){suffix}"
            ) from None
        except URLError as error:
            reason = getattr(error, "reason", None)
            raise RuntimeError(
                f"Connexion HTTPS à Brevo impossible ({reason or 'erreur réseau'})."
            ) from None


def get_mailer(settings: Annotated[Settings, Depends(get_settings)]) -> Mailer:
    if settings.mail_backend == "smtp":
        return SmtpMailer(settings)
    if settings.mail_backend == "brevo":
        return BrevoMailer(settings)
    return ConsoleMailer()


def send_safely(mailer: Mailer, message: OutgoingEmail) -> None:
    """À utiliser en tâche de fond : un échec du fournisseur est journalisé, jamais propagé."""
    try:
        mailer.send(message)
    except Exception:  # noqa: BLE001 - le service de messagerie est externe
        logger.exception("Échec d’envoi de l’e-mail « %s » à %s", message.subject, message.to)


# --- Modèles de messages -------------------------------------------------------------

SIGNATURE = "\n\n— MNEMIA, plateforme des mémoires du département Informatique et Télécommunications (ENSPD)"


def email_confirmation_message(*, to: str, full_name: str, link: str, hours: int) -> OutgoingEmail:
    return OutgoingEmail(
        to=to,
        subject="MNEMIA — Confirme ton adresse électronique",
        body=(
            f"Bonjour {full_name},\n\n"
            "Ton inscription sur MNEMIA a bien été enregistrée. Pour confirmer ton adresse "
            "électronique, ouvre ce lien :\n\n"
            f"{link}\n\n"
            f"Le lien reste valable {hours} heures. Après confirmation, ton compte restera en "
            "attente jusqu’à sa validation par un administrateur du département.\n\n"
            "Si tu n’es pas à l’origine de cette inscription, ignore ce message."
            f"{SIGNATURE}"
        ),
    )


def password_reset_message(*, to: str, full_name: str, link: str, minutes: int) -> OutgoingEmail:
    return OutgoingEmail(
        to=to,
        subject="MNEMIA — Réinitialisation du mot de passe",
        body=(
            f"Bonjour {full_name},\n\n"
            "Une demande de réinitialisation du mot de passe de ton compte MNEMIA a été reçue. "
            "Pour choisir un nouveau mot de passe, ouvre ce lien :\n\n"
            f"{link}\n\n"
            f"Le lien reste valable {minutes} minutes et ne peut servir qu’une fois.\n\n"
            "Si tu n’as rien demandé, ignore ce message : ton mot de passe actuel reste valable."
            f"{SIGNATURE}"
        ),
    )


def password_changed_message(*, to: str, full_name: str) -> OutgoingEmail:
    return OutgoingEmail(
        to=to,
        subject="MNEMIA — Ton mot de passe a été modifié",
        body=(
            f"Bonjour {full_name},\n\n"
            "Le mot de passe de ton compte MNEMIA vient d’être modifié et les autres sessions "
            "ouvertes ont été fermées.\n\n"
            "Si tu n’es pas à l’origine de ce changement, utilise immédiatement « Mot de passe "
            "oublié » puis préviens l’administrateur du département."
            f"{SIGNATURE}"
        ),
    )


def account_validated_message(*, to: str, full_name: str) -> OutgoingEmail:
    return OutgoingEmail(
        to=to,
        subject="MNEMIA — Ton compte est activé",
        body=(
            f"Bonjour {full_name},\n\n"
            "Ton compte MNEMIA a été validé. Tu peux maintenant te connecter à la plateforme."
            f"{SIGNATURE}"
        ),
    )


def account_rejected_message(
    *, to: str, full_name: str, reason: str | None
) -> OutgoingEmail:
    reason_text = f"\n\nMotif communiqué : {reason}" if reason else ""
    return OutgoingEmail(
        to=to,
        subject="MNEMIA — Décision concernant ta demande de compte",
        body=(
            f"Bonjour {full_name},\n\n"
            "Après examen, ta demande de création de compte MNEMIA n’a pas été acceptée."
            f"{reason_text}\n\n"
            "Si tu penses qu’il s’agit d’une erreur, contacte le secrétariat du département."
            f"{SIGNATURE}"
        ),
    )
