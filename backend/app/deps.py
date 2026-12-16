import jwt
from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .db import get_db
from .errors import ApiError
from .models import User
from .security import decode_token


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    auth = request.headers.get("authorization", "")
    if not auth.lower().startswith("bearer "):
        raise ApiError(401, "not_authenticated", "Connexion requise.")
    try:
        data = decode_token(auth[7:].strip(), "access")
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "session_expired", "Votre session a expiré. Reconnectez-vous.")
    except jwt.InvalidTokenError:
        raise ApiError(401, "not_authenticated", "Connexion requise.")
    user = db.get(User, int(data["sub"]))
    if not user or user.status != "active":
        raise ApiError(401, "not_authenticated", "Connexion requise.")
    return user


def require_roles(*allowed: str):
    """Autorise l'utilisateur s'il possède au moins un des rôles (admin passe toujours)."""

    def dep(user: User = Depends(current_user)) -> User:
        roles = set(user.roles or [])
        if "admin" in roles or roles & set(allowed):
            return user
        raise ApiError(
            403,
            "forbidden",
            "Votre compte n'a pas les droits pour accéder à cette page.",
            roles=sorted(roles),
        )

    return dep
