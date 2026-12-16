import hashlib
import secrets
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from .config import settings

ALGO = "HS256"


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)  # UTC naïf, cohérent avec SQLite


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


# Hash factice : on compare toujours un mot de passe, même pour une adresse inconnue,
# pour ne pas révéler par le temps de réponse si un compte existe.
_DUMMY_HASH = hash_password(secrets.token_urlsafe(16))


def verify_password(password: str, hashed: str | None) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), (hashed or _DUMMY_HASH).encode()) and hashed is not None
    except ValueError:
        return False


def create_access_token(user_id: int, roles: list[str]) -> str:
    now = utcnow()
    payload = {
        "sub": str(user_id),
        "roles": roles,
        "typ": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_minutes),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGO)


def create_confirm_token(user_id: int, nonce: str) -> str:
    now = utcnow()
    payload = {
        "sub": str(user_id),
        "nonce": nonce,
        "typ": "confirm",
        "exp": now + timedelta(hours=settings.confirm_token_hours),
    }
    return jwt.encode(payload, settings.secret_key, algorithm=ALGO)


def decode_token(token: str, expected_typ: str) -> dict:
    """Lève jwt.ExpiredSignatureError / jwt.InvalidTokenError."""
    data = jwt.decode(token, settings.secret_key, algorithms=[ALGO])
    if data.get("typ") != expected_typ:
        raise jwt.InvalidTokenError("type de jeton inattendu")
    return data


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
