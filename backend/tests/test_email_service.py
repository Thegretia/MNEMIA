import json
from urllib.error import HTTPError

import pytest
from pydantic import SecretStr

from backend.core.config import Settings
from backend.services import email as email_service
from backend.services.email import BrevoMailer, OutgoingEmail, get_mailer


class FakeResponse:
    status = 201

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


def brevo_settings() -> Settings:
    return Settings(
        _env_file=None,
        mail_backend="brevo",
        mail_from="MNEMIA <no-reply@example.org>",
        brevo_api_key=SecretStr("unit-test-brevo-secret"),
    )


def test_brevo_mailer_posts_transactional_text_message(monkeypatch):
    captured = {}

    def fake_urlopen(request, timeout):
        captured["request"] = request
        captured["timeout"] = timeout
        return FakeResponse()

    monkeypatch.setattr(email_service, "urlopen", fake_urlopen)
    message = OutgoingEmail("person@example.net", "Confirme ton adresse", "Ouvre ce lien.")

    BrevoMailer(brevo_settings()).send(message)

    request = captured["request"]
    assert request.full_url == "https://api.brevo.com/v3/smtp/email"
    assert request.method == "POST"
    assert request.get_header("Api-key") == "unit-test-brevo-secret"
    assert captured["timeout"] == 15
    assert json.loads(request.data) == {
        "sender": {"name": "MNEMIA", "email": "no-reply@example.org"},
        "to": [{"email": "person@example.net"}],
        "subject": "Confirme ton adresse",
        "textContent": "Ouvre ce lien.",
    }


def test_get_mailer_selects_brevo_transport():
    assert isinstance(get_mailer(brevo_settings()), BrevoMailer)


def test_brevo_mailer_reports_api_rejection_without_exposing_key(monkeypatch):
    def fail_urlopen(_request, timeout):
        raise HTTPError(
            "https://api.brevo.com/v3/smtp/email",
            401,
            "Unauthorized",
            {},
            None,
        )

    monkeypatch.setattr(email_service, "urlopen", fail_urlopen)

    with pytest.raises(RuntimeError, match="HTTP 401") as raised:
        BrevoMailer(brevo_settings()).send(
            OutgoingEmail("person@example.net", "Test", "Body")
        )

    assert "unit-test-brevo-secret" not in str(raised.value)
