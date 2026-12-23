"""Inscription, confirmation d’adresse, mot de passe oublié, profil et changement de mot de passe."""

import re
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from backend.services import accounts
from sqlalchemy import select

from backend.core.security import (
    PASSWORD_RESET_PURPOSE,
    create_action_token,
)
from backend.db.models.audit import AuditLog
from backend.db.models.identity import User
from backend.db.seed import seed_initial_data
from backend.domain.enums import AccountStatus
from backend.domain.password_policy import password_problems
from backend.tests.conftest import SyncASGIClient


PASSWORD = "MotDePasse2026"
NEW_PASSWORD = "NouveauSecret2027"
STUDENT = {
    "profile_type": "student",
    "full_name": "  Awa   Ngono ",
    "email": "Awa.Ngono@Example.org",
    "password": PASSWORD,
    "matricule": "21enspd0042",
}
TEACHER = {
    "profile_type": "teacher",
    "full_name": "Paul Mbarga",
    "email": "paul.mbarga@example.org",
    "password": PASSWORD,
    "grade": "Maître de conférences",
}


@pytest.fixture(autouse=True)
def roles(session):
    seed_initial_data(
        session,
        email="admin@mnemia.org",
        password="MNEMIA-test-super-admin-2026!",
        full_name="Admin",
    )
    session.commit()


def token_from(message) -> str:
    link = re.search(r"https?://\S+", message.body).group(0)
    return parse_qs(urlparse(link).query)["token"][0]


def get_user(session, email: str) -> User:
    session.expire_all()
    return session.scalar(select(User).where(User.email == email))


def activate(session, email: str) -> User:
    """Simule la validation par un administrateur (hors du périmètre de ces routes)."""
    user = get_user(session, email)
    user.account_status = AccountStatus.ACTIVE
    session.commit()
    return user


def login(client, email: str, password: str):
    return client.post("/api/v1/auth/login", json={"email": email, "password": password})


def csrf(client) -> dict[str, str]:
    return {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}


def register_active_student(client, session) -> None:
    assert client.post("/api/v1/auth/register", json=STUDENT).status_code == 201
    activate(session, "awa.ngono@example.org")
    assert login(client, "awa.ngono@example.org", PASSWORD).status_code == 200


# --- Inscription -------------------------------------------------------------------------


def test_student_registration_creates_a_pending_account_and_sends_a_link(client, session, outbox):
    response = client.post("/api/v1/auth/register", json=STUDENT)

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "awa.ngono@example.org"
    assert body["account_status"] == "pending"
    assert body["profile_type"] == "student"

    user = get_user(session, "awa.ngono@example.org")
    assert user.full_name == "Awa Ngono"
    assert user.matricule == "21ENSPD0042"
    assert user.email_verified_at is None
    assert user.password_hash != PASSWORD
    assert [a.role.code for a in user.role_assignments] == ["student"]

    assert len(outbox.messages) == 1
    assert outbox.messages[0].to == "awa.ngono@example.org"
    assert "http://localhost:5173/confirmer-email?token=" in outbox.messages[0].body
    # Le compte en attente ne permet pas encore de se connecter.
    assert login(client, "awa.ngono@example.org", PASSWORD).status_code == 401


def test_teacher_registration_records_the_grade_and_teacher_role(client, session):
    response = client.post("/api/v1/auth/register", json=TEACHER)

    assert response.status_code == 201, response.text
    user = get_user(session, "paul.mbarga@example.org")
    assert user.grade == "Maître de conférences"
    assert user.matricule is None
    assert [a.role.code for a in user.role_assignments] == ["teacher"]


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"matricule": None}, "matricule est obligatoire"),
        ({"profile_type": "teacher", "matricule": None}, "grade est obligatoire"),
        ({"password": "court1"}, "au moins 10 caractères"),
        ({"password": "sanschiffreici"}, "au moins un chiffre"),
        ({"profile_type": "admin_staff"}, "profile_type"),
        ({"email": "pas-une-adresse"}, "email"),
        ({"full_name": " "}, "nom complet"),
    ],
)
def test_registration_rejects_invalid_data(client, outbox, changes, expected):
    response = client.post("/api/v1/auth/register", json={**STUDENT, **changes})

    assert response.status_code == 422
    assert expected in response.text
    assert outbox.messages == []


def test_registration_refuses_an_existing_email_or_matricule(client):
    assert client.post("/api/v1/auth/register", json=STUDENT).status_code == 201

    same_email = client.post(
        "/api/v1/auth/register",
        json={**STUDENT, "email": "AWA.NGONO@example.org", "matricule": "OTHER01"},
    )
    assert same_email.status_code == 409
    assert "adresse électronique" in same_email.json()["detail"]

    same_matricule = client.post(
        "/api/v1/auth/register", json={**STUDENT, "email": "autre@example.org"}
    )
    assert same_matricule.status_code == 409
    assert "matricule" in same_matricule.json()["detail"]


def test_registration_cannot_create_an_administrator(client, session):
    response = client.post(
        "/api/v1/auth/register", json={**STUDENT, "roles": ["super_admin"]}
    )
    assert response.status_code == 201
    user = get_user(session, "awa.ngono@example.org")
    assert [a.role.code for a in user.role_assignments] == ["student"]


# --- Confirmation de l’adresse -------------------------------------------------------------


def test_email_confirmation_marks_the_address_but_keeps_the_account_pending(
    client, session, outbox
):
    client.post("/api/v1/auth/register", json=STUDENT)
    token = token_from(outbox.messages[0])

    response = client.post("/api/v1/auth/email/confirm", json={"token": token})

    assert response.status_code == 200, response.text
    assert response.json()["account_status"] == "pending"
    assert "validation" in response.json()["message"]
    user = get_user(session, "awa.ngono@example.org")
    assert user.email_verified_at is not None
    assert user.account_status == AccountStatus.PENDING

    again = client.post("/api/v1/auth/email/confirm", json={"token": token})
    assert again.status_code == 200


def test_email_confirmation_rejects_forged_or_wrong_purpose_tokens(client, session, settings):
    client.post("/api/v1/auth/register", json=STUDENT)
    user = get_user(session, "awa.ngono@example.org")

    forged = client.post("/api/v1/auth/email/confirm", json={"token": "x" * 40})
    assert forged.status_code == 400

    reset_token = create_action_token(
        user_id=user.id,
        purpose=PASSWORD_RESET_PURPOSE,
        fingerprint="whatever",
        lifetime=timedelta(minutes=5),
        settings=settings,
    )
    wrong_purpose = client.post("/api/v1/auth/email/confirm", json={"token": reset_token})
    assert wrong_purpose.status_code == 400
    assert get_user(session, "awa.ngono@example.org").email_verified_at is None


def test_expired_confirmation_link_is_refused(client, session, outbox, settings):
    expired_settings = settings.model_copy(update={"email_confirmation_token_hours": -1})
    client.post("/api/v1/auth/register", json=STUDENT)
    user = get_user(session, "awa.ngono@example.org")
    from backend.services.accounts import build_confirmation_email

    token = token_from(build_confirmation_email(user, expired_settings))
    response = client.post("/api/v1/auth/email/confirm", json={"token": token})

    assert response.status_code == 400
    assert "expiré" in response.json()["detail"]


def test_resend_confirmation_does_not_reveal_unknown_addresses(client, session, outbox):
    unknown = client.post(
        "/api/v1/auth/email/resend-confirmation", json={"email": "inconnu@example.org"}
    )
    assert unknown.status_code == 202
    assert outbox.messages == []

    client.post("/api/v1/auth/register", json=STUDENT)
    known = client.post(
        "/api/v1/auth/email/resend-confirmation", json={"email": "awa.ngono@example.org"}
    )
    assert known.status_code == 202
    assert known.json() == unknown.json()
    assert len(outbox.messages) == 2

    client.post("/api/v1/auth/email/confirm", json={"token": token_from(outbox.messages[1])})
    client.post("/api/v1/auth/email/resend-confirmation", json={"email": "awa.ngono@example.org"})
    assert len(outbox.messages) == 2


# --- Mot de passe oublié ---------------------------------------------------------------------


def test_forgot_password_does_not_reveal_unknown_addresses(client, outbox):
    unknown = client.post("/api/v1/auth/password/forgot", json={"email": "x@example.org"})
    client.post("/api/v1/auth/register", json=STUDENT)
    outbox.messages.clear()
    known = client.post("/api/v1/auth/password/forgot", json={"email": "awa.ngono@example.org"})

    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()
    assert len(outbox.messages) == 1
    assert "/reinitialiser-mot-de-passe?token=" in outbox.messages[0].body


def test_password_reset_replaces_the_password_once_and_unlocks_the_account(
    client, session, outbox
):
    register_active_student(client, session)
    user = get_user(session, "awa.ngono@example.org")
    user.failed_login_attempts = 5
    user.locked_until = datetime.now(UTC) + timedelta(minutes=15)
    session.commit()
    outbox.messages.clear()

    client.post("/api/v1/auth/password/forgot", json={"email": "awa.ngono@example.org"})
    token = token_from(outbox.messages[0])
    response = client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": NEW_PASSWORD}
    )

    assert response.status_code == 200, response.text
    # L’ancienne session ouverte avant la réinitialisation est fermée.
    assert client.get("/api/v1/profile").status_code == 401
    assert login(client, "awa.ngono@example.org", PASSWORD).status_code == 401
    assert login(client, "awa.ngono@example.org", NEW_PASSWORD).status_code == 200
    assert "a été modifié" in outbox.messages[-1].subject

    reused = client.post(
        "/api/v1/auth/password/reset", json={"token": token, "new_password": "EncoreAutre2028"}
    )
    assert reused.status_code == 400


def test_password_reset_requires_a_strong_password(client, session, outbox):
    client.post("/api/v1/auth/register", json=STUDENT)
    client.post("/api/v1/auth/password/forgot", json={"email": "awa.ngono@example.org"})
    token = token_from(outbox.messages[-1])

    weak = client.post("/api/v1/auth/password/reset", json={"token": token, "new_password": "123"})

    assert weak.status_code == 422


def test_disabled_accounts_receive_no_reset_link(client, session, outbox):
    client.post("/api/v1/auth/register", json=STUDENT)
    user = get_user(session, "awa.ngono@example.org")
    user.account_status = AccountStatus.DISABLED
    session.commit()
    outbox.messages.clear()

    response = client.post("/api/v1/auth/password/forgot", json={"email": "awa.ngono@example.org"})

    assert response.status_code == 202
    assert outbox.messages == []


# --- Profil --------------------------------------------------------------------------------


def test_profile_requires_a_session(client):
    assert client.get("/api/v1/profile").status_code == 401


def test_user_reads_and_updates_their_profile(client, session):
    register_active_student(client, session)

    profile = client.get("/api/v1/profile")
    assert profile.status_code == 200
    assert profile.json()["matricule"] == "21ENSPD0042"
    assert profile.json()["roles"] == ["student"]

    without_csrf = client.patch("/api/v1/profile", json={"full_name": "Awa Bella"})
    assert without_csrf.status_code == 403

    updated = client.patch(
        "/api/v1/profile", json={"full_name": "Awa Bella", "grade": "Doctorante"}, headers=csrf(client)
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["full_name"] == "Awa Bella"
    assert updated.json()["grade"] == "Doctorante"
    assert get_user(session, "awa.ngono@example.org").full_name == "Awa Bella"


def test_profile_update_enforces_role_rules_and_uniqueness(client, session):
    client.post("/api/v1/auth/register", json={**STUDENT, "email": "b@example.org", "matricule": "B01"})
    register_active_student(client, session)
    headers = csrf(client)

    assert client.patch("/api/v1/profile", json={"matricule": ""}, headers=headers).status_code == 422
    assert client.patch("/api/v1/profile", json={"matricule": "b01"}, headers=headers).status_code == 409
    assert client.patch("/api/v1/profile", json={"full_name": None}, headers=headers).status_code == 422
    email_change = client.patch(
        "/api/v1/profile", json={"email": "pirate@example.org"}, headers=headers
    )
    assert email_change.status_code == 422


# --- Changement de mot de passe -------------------------------------------------------------


def test_change_password_keeps_this_session_and_closes_the_others(app, client, session, outbox):
    register_active_student(client, session)
    other_device = SyncASGIClient(app)
    try:
        assert login(other_device, "awa.ngono@example.org", PASSWORD).status_code == 200

        wrong = client.post(
            "/api/v1/profile/password",
            json={"current_password": "Mauvais12345", "new_password": NEW_PASSWORD},
            headers=csrf(client),
        )
        assert wrong.status_code == 400

        same = client.post(
            "/api/v1/profile/password",
            json={"current_password": PASSWORD, "new_password": PASSWORD},
            headers=csrf(client),
        )
        assert same.status_code == 422

        old_csrf = client.cookies.get("mnemia_csrf")
        changed = client.post(
            "/api/v1/profile/password",
            json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
            headers=csrf(client),
        )
        assert changed.status_code == 200, changed.text
        assert client.cookies.get("mnemia_csrf") != old_csrf

        assert client.get("/api/v1/profile").status_code == 200
        assert other_device.get("/api/v1/profile").status_code == 401
        assert outbox.messages[-1].to == "awa.ngono@example.org"

        assert client.post("/api/v1/auth/logout", headers=csrf(client)).status_code == 204
        assert login(client, "awa.ngono@example.org", PASSWORD).status_code == 401
        assert login(client, "awa.ngono@example.org", NEW_PASSWORD).status_code == 200
    finally:
        other_device.close()


def test_sensitive_account_actions_are_written_to_the_audit_log(client, session, outbox):
    register_active_student(client, session)
    client.post(
        "/api/v1/profile/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=csrf(client),
    )

    session.expire_all()
    actions = set(session.scalars(select(AuditLog.action)).all())
    assert {"account.register", "account.password_change"} <= actions
    for entry in session.scalars(select(AuditLog)).all():
        assert PASSWORD not in str(entry.details)
        assert NEW_PASSWORD not in str(entry.details)


# --- Règle pure ----------------------------------------------------------------------------


def test_password_policy():
    assert password_problems("Robuste2026") == []
    assert "ne pas reprendre l’adresse électronique" in password_problems(
        "awa2026abcd", email="awa2026abcd@example.org"
    )
    assert " au début" in " ".join(password_problems(" Espace2026 "))


def test_change_password_refuses_the_account_email_and_is_rate_limited(client, session, outbox, monkeypatch):
    """MED-4 : la règle « pas d'e-mail » s'applique aussi au changement ; la route est limitée par compte."""
    from fastapi import HTTPException

    from backend.api import rate_limits

    register_active_student(client, session)
    with pytest.raises(accounts.AccountError) as refused:
        accounts._ensure_password_not_derived_from_email("awa2026abcd", "awa2026abcd@example.org")
    assert refused.value.status_code == 422 and "adresse" in refused.value.detail
    accounts._ensure_password_not_derived_from_email("Robuste2026", "awa2026abcd@example.org")

    seen = []

    def refuse(_request, _settings, **kwargs):
        seen.append(kwargs)
        raise HTTPException(status_code=429, detail="Trop de requêtes.")

    monkeypatch.setattr(rate_limits, "enforce_rate_limit", refuse)
    limited = client.post(
        "/api/v1/profile/password",
        json={"current_password": PASSWORD, "new_password": NEW_PASSWORD},
        headers=csrf(client),
    )
    assert limited.status_code == 429
    assert seen[0]["action"] == "password_change" and seen[0]["subject_limit"] == 5
