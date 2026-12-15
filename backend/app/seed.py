"""Comptes de démonstration : python -m app.seed   (dev uniquement)"""
import sys

from sqlalchemy import select

from .config import settings
from .db import Base, SessionLocal, engine
from .models import User
from .security import hash_password, utcnow

DEMO_PASSWORD = "Mnemia2026x"  # mot de passe de DÉMO, jamais utilisé en production

DEMO = [
    ("Eyenga Roger", "admin@enspd-udo.cm", "enseignant", "Chargé de cours", ["enseignant", "admin"]),
    ("Kamga Sylvie", "personnel@enspd-udo.cm", "enseignant", "Personnel administratif", ["personnel"]),
    ("Ngo Bassa Line", "line.ngobassa.valide@enspd-udo.cm", "etudiant", "22SDIA0147", ["etudiant"]),
    ("Pr. Mbarga Étienne", "mbarga@enspd-udo.cm", "enseignant", "Professeur", ["enseignant"]),
]


def run() -> None:
    if settings.is_prod:
        sys.exit("Refus : seed de démonstration interdit quand ENV=prod")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        for name, email, profile, ident, roles in DEMO:
            if db.scalar(select(User).where(User.email == email)):
                continue
            db.add(User(full_name=name, email=email, profile=profile, identifier=ident,
                        password_hash=hash_password(DEMO_PASSWORD), roles=roles, status="active",
                        email_confirmed_at=utcnow(), validated_at=utcnow()))
        db.commit()
    print(f"Comptes de démonstration prêts (mot de passe : {DEMO_PASSWORD})")
    for _, email, *_ in DEMO:
        print(" -", email)


if __name__ == "__main__":
    run()
