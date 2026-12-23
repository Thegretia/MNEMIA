from sqlalchemy import func, select

from backend.core.security import verify_password
from backend.db.models.catalog import Memory, Program
from backend.db.models.identity import Role, User, UserRole
from backend.db.models.reference import AcademicYear, Teacher
from backend.db.seed_demo import DEMO_DOMAIN, generate_demo_password, seed_demo_data


def test_demo_seed_is_repeatable_and_keeps_all_demo_accounts_active(session):
    demo_password = generate_demo_password()
    first = seed_demo_data(session, demo_password)
    session.commit()
    second = seed_demo_data(session, generate_demo_password())
    session.commit()

    assert first == second
    assert first == {
        "teachers": 50,
        "students": 50,
        "admin_staff": 3,
        "administrators": 1,
        "programs": 29,
        "academic_years": 4,
    }
    assert session.scalar(select(func.count()).select_from(Program)) == 29
    assert session.scalar(select(func.count()).select_from(AcademicYear)) == 4
    assert session.scalar(select(func.count()).select_from(Teacher)) == 50
    assert session.scalar(select(func.count()).select_from(Memory)) == 0

    users = list(session.scalars(select(User).where(User.email.like(f"%@{DEMO_DOMAIN}"))))
    assert len(users) == 104
    assert len({user.email for user in users}) == 104
    assert len({user.matricule for user in users}) == 104
    assert all(user.account_status.value == "active" for user in users)
    assert all(user.email_verified_at is not None for user in users)
    assert verify_password(demo_password, users[0].password_hash)  # une relance ne réécrit pas les mots de passe
    assert demo_password != "123456" and len(demo_password) >= 16

    role_counts = dict(
        session.execute(
            select(Role.code, func.count(UserRole.user_id))
            .join(UserRole, UserRole.role_id == Role.id)
            .join(User, User.id == UserRole.user_id)
            .where(User.email.like(f"%@{DEMO_DOMAIN}"))
            .group_by(Role.code)
        ).all()
    )
    assert role_counts == {
        "student": 50,
        "teacher": 50,
        "admin_staff": 3,
        "administrator": 1,
    }


def test_demo_seeder_refuses_production(monkeypatch):
    import pytest

    from backend.core.config import Settings
    from backend.db import seed_demo

    monkeypatch.setattr("sys.argv", ["seed_demo", "--confirm-demo-data"])
    monkeypatch.setattr(seed_demo, "get_settings", lambda: Settings.model_construct(app_env="production"))
    with pytest.raises(SystemExit, match="APP_ENV=production"):
        seed_demo.main()
