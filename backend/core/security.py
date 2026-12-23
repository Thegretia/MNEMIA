import hashlib
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from pwdlib import PasswordHash

from backend.core.config import Settings


password_hash = PasswordHash.recommended()


def hash_password(plain_password: str) -> str:
    return password_hash.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


# Empreinte Argon2 réelle d'un mot de passe jeté : sert à dépenser le même temps de calcul quand
# le compte n'existe pas, pour ne pas révéler les adresses inscrites par le temps de réponse.
_DUMMY_HASH = password_hash.hash("mnemia-dummy-password-never-valid")


def verify_password_dummy(plain_password: str) -> None:
    password_hash.verify(plain_password, _DUMMY_HASH)


def create_access_token(
    *, user_id: UUID, token_version: int, csrf_token: str, settings: Settings
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "ver": token_version,
        "csrf": csrf_token,
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_access_minutes),
        "jti": str(uuid4()),
        "type": "access",
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_access_token(token: str, settings: Settings) -> dict[str, object]:
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "ver", "exp", "type", "csrf"]},
    )
    if payload.get("type") != "access":
        raise jwt.InvalidTokenError("Unexpected token type")
    return payload


# --- Jetons à usage unique envoyés par e-mail -------------------------------------
# Ils sont signés (JWT) et ne demandent aucune table : chaque jeton contient une
# empreinte de l’état du compte au moment de l’envoi. Quand cet état change
# (adresse confirmée, mot de passe remplacé), l’empreinte ne correspond plus et
# le jeton devient inutilisable. Leur « type » diffère de « access » : ils ne
# peuvent donc jamais servir de session.

EMAIL_CONFIRMATION_PURPOSE = "email_confirmation"
PASSWORD_RESET_PURPOSE = "password_reset"


def state_fingerprint(*parts: str) -> str:
    """Empreinte courte de valeurs du compte; toute modification invalide le jeton."""
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()
    return digest[:32]


def create_action_token(
    *,
    user_id: UUID,
    purpose: str,
    fingerprint: str,
    lifetime: timedelta,
    settings: Settings,
) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "type": purpose,
        "fp": fingerprint,
        "iat": now,
        "exp": now + lifetime,
        "jti": str(uuid4()),
    }
    return jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm=settings.jwt_algorithm,
    )


def decode_action_token(token: str, *, purpose: str, settings: Settings) -> tuple[UUID, str]:
    """Retourne (identifiant utilisateur, empreinte) ou lève jwt.InvalidTokenError."""
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=[settings.jwt_algorithm],
        options={"require": ["sub", "type", "fp", "exp"]},
    )
    if payload.get("type") != purpose:
        raise jwt.InvalidTokenError("Unexpected token type")
    try:
        user_id = UUID(str(payload["sub"]))
    except ValueError as exc:
        raise jwt.InvalidTokenError("Invalid subject") from exc
    return user_id, str(payload["fp"])
