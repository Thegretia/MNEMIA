"""Outils partagés par les tests d’administration (comptes, référentiels, statistiques)."""

from datetime import UTC, datetime

from sqlalchemy import select

from backend.core.security import hash_password
from backend.db.models.identity import Role, User, UserRole
from backend.db.seed import seed_initial_data
from backend.domain.enums import AccountStatus


SUPER_ADMIN_EMAIL = "root@mnemia.org"
SUPER_ADMIN_PASSWORD = "MNEMIA-test-super-admin-2026!"
USER_PASSWORD = "MotDePasse2026"


def seed_super_admin(session) -> User:
    seed_initial_data(
        session,
        email=SUPER_ADMIN_EMAIL,
        password=SUPER_ADMIN_PASSWORD,
        full_name="Super Admin",
    )
    session.commit()
    return session.scalar(select(User).where(User.email == SUPER_ADMIN_EMAIL))


def create_user(
    session,
    email: str,
    *roles: str,
    status: AccountStatus = AccountStatus.ACTIVE,
    verified: bool = True,
    full_name: str | None = None,
) -> User:
    user = User(
        full_name=full_name or email.split("@")[0].replace(".", " ").title(),
        email=email,
        password_hash=hash_password(USER_PASSWORD),
        account_status=status,
        email_verified_at=datetime.now(UTC) if verified else None,
    )
    session.add(user)
    session.flush()
    for code in roles:
        role = session.scalar(select(Role).where(Role.code == code))
        session.add(UserRole(user_id=user.id, role_id=role.id, is_active=True))
    session.commit()
    return user


def login(client, email: str, password: str = USER_PASSWORD) -> dict[str, str]:
    """Ouvre une session et renvoie l’en-tête CSRF à joindre aux écritures."""
    response = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies.get("mnemia_csrf")}


def login_super_admin(client) -> dict[str, str]:
    return login(client, SUPER_ADMIN_EMAIL, SUPER_ADMIN_PASSWORD)
