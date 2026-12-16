"""Validation manuelle d'un compte en attendant l'écran Comptes et rôles (tâche 18).
Usage : python -m app.cli validate adresse@exemple.cm"""
import sys

from sqlalchemy import select

from .db import SessionLocal
from .models import User
from .security import utcnow


def main() -> None:
    if len(sys.argv) != 3 or sys.argv[1] not in ("validate", "disable"):
        sys.exit(__doc__)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == sys.argv[2].lower()))
        if not user:
            sys.exit("Compte introuvable")
        user.status = "active" if sys.argv[1] == "validate" else "disabled"
        user.validated_at = utcnow() if sys.argv[1] == "validate" else user.validated_at
        db.commit()
        print(f"{user.email} → {user.status}")


if __name__ == "__main__":
    main()
