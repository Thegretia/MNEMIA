import logging
import smtplib
from email.message import EmailMessage

from .config import settings

log = logging.getLogger("mnemia.mail")

# Boîte d'envoi en mémoire (dev uniquement) : permet de récupérer les liens sans SMTP.
OUTBOX: list[dict] = []


def send_mail(to: str, subject: str, body: str) -> None:
    if not settings.smtp_host:
        log.info("[MAIL non envoyé, SMTP absent] à=%s sujet=%s\n%s", to, subject, body)
        if not settings.is_prod:
            OUTBOX.append({"to": to, "subject": subject, "body": body})
            del OUTBOX[:-50]
        return
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = settings.mail_from, to, subject
    msg.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as s:
            s.starttls()
            if settings.smtp_user:
                s.login(settings.smtp_user, settings.smtp_password)
            s.send_message(msg)
    except Exception:  # l'échec d'un e-mail ne doit jamais casser la requête
        log.exception("Échec d'envoi de l'e-mail à %s", to)
