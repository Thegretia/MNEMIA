from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base
from .security import utcnow

ROLES = ("etudiant", "enseignant", "personnel", "admin")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    # Profil déclaré à l'inscription : "etudiant" ou "enseignant"
    profile: Mapped[str] = mapped_column(String(20))
    # Matricule (étudiant) ou grade (enseignant)
    identifier: Mapped[str] = mapped_column(String(60))
    password_hash: Mapped[str] = mapped_column(String(100))
    # Rôles actifs (cumul possible) : etudiant, enseignant, personnel, admin
    roles: Mapped[list[str]] = mapped_column(JSON, default=list)
    # pending (en attente de validation) | active | disabled
    status: Mapped[str] = mapped_column(String(20), default="pending")
    confirm_nonce: Mapped[str | None] = mapped_column(String(64), nullable=True)
    email_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    validated_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    @property
    def email_confirmed(self) -> bool:
        return self.email_confirmed_at is not None


class LoginAttempt(Base):
    """Compteur d'échecs par adresse (existante ou non : même comportement visible)."""

    __tablename__ = "login_attempts"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    failures: Mapped[int] = mapped_column(Integer, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
