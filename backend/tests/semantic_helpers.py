from datetime import date

from sqlalchemy import select

from backend.core.security import hash_password
from backend.db.models.catalog import Memory
from backend.db.models.identity import Role, User, UserRole
from backend.db.seed import seed_initial_data
from backend.domain.enums import AccessLevel, AccountStatus, PublicationStatus, ReviewStatus

PASSWORD = "MNEMIA-test-password-2026!"
ADMIN_EMAIL = "admin@mnemia.org"


def seed_roles(session) -> None:
    seed_initial_data(session, email=ADMIN_EMAIL, password=PASSWORD, full_name="Admin Test")
    session.commit()


def make_user(session, email: str, role_code: str) -> User:
    user = User(
        full_name=email.split("@")[0],
        email=email,
        password_hash=hash_password(PASSWORD),
        account_status=AccountStatus.ACTIVE,
    )
    session.add(user)
    session.flush()
    role = session.scalar(select(Role).where(Role.code == role_code))
    session.add(UserRole(user_id=user.id, role_id=role.id, is_active=True))
    session.commit()
    return user


def make_memory(
    session,
    theme: str,
    *,
    year: int | None = 2025,
    publication: PublicationStatus = PublicationStatus.PUBLISHED,
    review: ReviewStatus = ReviewStatus.APPROVED,
    access: AccessLevel = AccessLevel.NORMAL,
    embargo_until: date | None = None,
) -> Memory:
    memory = Memory(
        theme=theme,
        year=year,
        publication_status=publication,
        review_status=review,
        access_level=access,
        embargo_until=embargo_until,
    )
    session.add(memory)
    session.commit()
    return memory


def login(client, email: str) -> str:
    response = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200, response.text
    return client.cookies.get("mnemia_csrf")
