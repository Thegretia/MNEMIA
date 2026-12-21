from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.core.config import Settings, get_settings
from backend.core.security import hash_password
from backend.db.models.identity import Role, User, UserRole
from backend.db.session import get_session_factory
from backend.domain.enums import AccountStatus


ROLE_DEFINITIONS = (
    ("student", "Étudiant", "Compte étudiant.", None),
    ("teacher", "Enseignant", "Compte enseignant et suivi des encadrements.", None),
    (
        "admin_staff",
        "Personnel administratif",
        "Import, revue, publication et archivage des mémoires.",
        None,
    ),
    ("administrator", "Administrateur", "Administration des comptes et référentiels.", "admin_staff"),
    ("super_admin", "Super administrateur", "Compte initial de gestion complète.", "administrator"),
)


@dataclass(frozen=True)
class SeedResult:
    user_id: str
    email: str
    created: bool
    roles_created: int


def seed_initial_data(
    session: Session,
    *,
    email: str,
    password: str,
    full_name: str,
) -> SeedResult:
    """Create role references and the first super admin; safe to run repeatedly."""
    normalized_email = email.strip().casefold()
    if "@" not in normalized_email or len(normalized_email) > 320:
        raise ValueError("SEED_SUPERADMIN_EMAIL doit être une adresse e-mail valide.")
    if len(password) < 16 or "change_me" in password.casefold():
        raise ValueError(
            "SEED_SUPERADMIN_PASSWORD doit contenir au moins 16 caractères et être remplacé."
        )
    if not full_name.strip():
        raise ValueError("Le nom du super administrateur ne peut pas être vide.")

    roles, roles_created = ensure_roles(session)
    session.flush()
    user = session.scalar(select(User).where(User.email == normalized_email))
    created = user is None
    if user is None:
        user = User(
            full_name=full_name.strip(),
            email=normalized_email,
            password_hash=hash_password(password),
            account_status=AccountStatus.ACTIVE,
            email_verified_at=datetime.now(UTC),
        )
        session.add(user)
        session.flush()

    assignment = session.get(UserRole, (user.id, roles["super_admin"].id))
    if assignment is None:
        session.add(
            UserRole(user_id=user.id, role_id=roles["super_admin"].id, is_active=True)
        )
    session.flush()
    return SeedResult(
        user_id=str(user.id),
        email=user.email,
        created=created,
        roles_created=roles_created,
    )


def ensure_roles(session: Session) -> tuple[dict[str, Role], int]:
    """Idempotently create role references and restore their hierarchy."""
    roles: dict[str, Role] = {}
    roles_created = 0
    for code, name, description, _ in ROLE_DEFINITIONS:
        role = session.scalar(select(Role).where(Role.code == code))
        if role is None:
            role = Role(code=code, name=name, description=description, is_system_role=True)
            session.add(role)
            roles_created += 1
        else:
            role.name = name
            role.description = description
        roles[code] = role

    session.flush()
    for code, _, _, parent_code in ROLE_DEFINITIONS:
        roles[code].parent_role = roles.get(parent_code) if parent_code else None

    session.flush()
    return roles, roles_created


def run_seed(settings: Settings | None = None) -> SeedResult:
    settings = settings or get_settings()
    email = settings.seed_superadmin_email
    password = (
        settings.seed_superadmin_password.get_secret_value()
        if settings.seed_superadmin_password
        else None
    )
    if not email or not password:
        raise RuntimeError(
            "Configure SEED_SUPERADMIN_EMAIL et SEED_SUPERADMIN_PASSWORD dans .env avant le seeding."
        )

    with get_session_factory().begin() as session:
        result = seed_initial_data(
            session,
            email=email,
            password=password,
            full_name=settings.seed_superadmin_name,
        )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Crée les rôles et le super administrateur MNEMIA.")
    parser.parse_args()
    try:
        result = run_seed()
    except Exception as exc:
        raise SystemExit(f"Échec du seeding : {exc}") from exc
    action = "créé" if result.created else "déjà présent, rôles vérifiés"
    print(
        f"Seeding terminé : super admin {result.email} {action}; "
        f"{result.roles_created} rôle(s) créé(s)."
    )


if __name__ == "__main__":
    main()
