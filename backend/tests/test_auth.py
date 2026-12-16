import re

from sqlalchemy import select

from app.db import SessionLocal
from app.mailer import OUTBOX
from app.models import User

REG = {
    "profile": "etudiant", "full_name": "Ngo Bassa Line", "email": "line.ngobassa@enspd-udo.cm",
    "identifier": "22SDIA0147", "password": "Secret2026ab", "password_confirm": "Secret2026ab",
}


def _token_from_outbox() -> str:
    return re.search(r"token=([\w\-\.]+)", OUTBOX[-1]["body"]).group(1)


def _activate(email):
    with SessionLocal() as db:
        u = db.scalar(select(User).where(User.email == email))
        u.status = "active"
        db.commit()


def test_register_validation(client):
    r = client.post("/api/auth/register", json={**REG, "password_confirm": "autre"})
    assert r.status_code == 422
    assert "password_confirm" in r.json()["detail"]["fields"]
    r = client.post("/api/auth/register", json={**REG, "password": "abcdefgh", "password_confirm": "abcdefgh"})
    assert "password" in r.json()["detail"]["fields"]
    r = client.post("/api/auth/register", json={**REG, "profile": "visiteur"})
    assert r.status_code == 422


def test_full_flow_register_confirm_pending_active(client):
    assert client.post("/api/auth/register", json=REG).status_code == 202
    assert len(OUTBOX) == 1
    # e-mail non confirmé
    r = client.post("/api/auth/login", json={"email": REG["email"], "password": REG["password"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "email_not_confirmed"
    # confirmation (idempotente)
    tok = _token_from_outbox()
    for _ in range(2):
        r = client.post("/api/auth/confirm-email", json={"token": tok})
        assert r.status_code == 200 and r.json()["status"] == "pending"
    # compte en attente
    r = client.post("/api/auth/login", json={"email": REG["email"], "password": REG["password"]})
    assert r.status_code == 403 and r.json()["detail"]["code"] == "account_pending"
    assert r.json()["detail"]["profile"] == "etudiant"
    # validation par l'administration
    _activate(REG["email"])
    r = client.post("/api/auth/login", json={"email": REG["email"], "password": REG["password"]})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == REG["email"] and me.json()["roles"] == ["etudiant"]


def test_register_does_not_reveal_existing_email(client):
    a = client.post("/api/auth/register", json=REG)
    b = client.post("/api/auth/register", json=REG)
    assert a.status_code == b.status_code == 202 and a.json() == b.json()
    assert "déjà un compte" in OUTBOX[-1]["subject"]


def test_bad_token(client):
    assert client.post("/api/auth/confirm-email", json={"token": "x"}).json()["detail"]["code"] == "token_invalid"


def test_lockout_after_five_failures(client):
    client.post("/api/auth/register", json=REG)
    client.post("/api/auth/confirm-email", json={"token": _token_from_outbox()})
    _activate(REG["email"])
    bad = {"email": REG["email"], "password": "mauvais123"}
    remaining = []
    for _ in range(4):
        r = client.post("/api/auth/login", json=bad)
        assert r.status_code == 401
        remaining.append(r.json()["detail"]["remaining_attempts"])
    assert remaining == [4, 3, 2, 1]
    r = client.post("/api/auth/login", json=bad)
    assert r.status_code == 423 and r.json()["detail"]["code"] == "account_locked"
    assert r.json()["detail"]["lock_minutes"] == 15
    # même avec le bon mot de passe, le compte reste bloqué
    r = client.post("/api/auth/login", json={"email": REG["email"], "password": REG["password"]})
    assert r.status_code == 423


def test_unknown_email_behaves_like_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "inconnu@enspd-udo.cm", "password": "nimportequoi1"})
    assert r.status_code == 401 and r.json()["detail"]["remaining_attempts"] == 4


def test_me_requires_auth(client):
    assert client.get("/api/auth/me").status_code == 401
