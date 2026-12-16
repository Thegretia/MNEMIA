"""Matrice des droits : fiches × utilisateurs. Écrite avant le score (plan P4)."""

from datetime import date, timedelta

import pytest
from sqlalchemy import select

from backend.db.models.catalog import Memory
from backend.domain.enums import AccessLevel, PublicationStatus
from backend.services.search.visibility import (
    is_staff,
    local_today,
    visible_memory_condition,
)
from backend.tests.search_factories import make_memory, make_user

from datetime import UTC, datetime

TODAY = date(2026, 12, 16)
WORD = "zircon"

MEMORY_KINDS = {
    "published_normal": dict(),
    "confidential": dict(access=AccessLevel.CONFIDENTIAL),
    "embargo_future": dict(access=AccessLevel.EMBARGOED, embargo_until=TODAY + timedelta(days=30)),
    "embargo_today": dict(access=AccessLevel.EMBARGOED, embargo_until=TODAY),
    "embargo_past": dict(access=AccessLevel.EMBARGOED, embargo_until=TODAY - timedelta(days=30)),
    "needs_review": dict(status=PublicationStatus.NEEDS_REVIEW),
    "unpublished": dict(status=PublicationStatus.UNPUBLISHED),
    "archived": dict(status=PublicationStatus.ARCHIVED),
}
NON_STAFF_SEES = {"published_normal", "embargo_past"}
STAFF_SEES = set(MEMORY_KINDS)

USER_KINDS = {
    "student": dict(role_codes=("student",)),
    "teacher": dict(role_codes=("teacher",)),
    "teacher_supervisor": dict(role_codes=("teacher",)),  # encadrant d'une fiche confidentielle
    "no_role": dict(role_codes=()),
    "admin_staff": dict(role_codes=("admin_staff",)),
    "administrator": dict(role_codes=("administrator",)),
    "super_admin": dict(role_codes=("super_admin",)),
    "inactive_staff": dict(role_codes=(), inactive_roles=("admin_staff",)),
}
STAFF_USERS = {"admin_staff", "administrator", "super_admin"}


@pytest.fixture
def catalogue(pg_session):
    ids = {}
    for kind, options in MEMORY_KINDS.items():
        supervisors = ("Pr Encadrant Fictif",) if kind == "confidential" else ()
        memory = make_memory(pg_session, f"Étude du {WORD} ({kind})", supervisors=supervisors, **options)
        ids[memory.id] = kind
    return ids


def visible_kinds(session, catalogue, user):
    rows = session.scalars(select(Memory.id).where(visible_memory_condition(user, TODAY))).all()
    return {catalogue[row] for row in rows}


@pytest.mark.parametrize("user_kind", USER_KINDS)
def test_visibility_matrix(pg_session, catalogue, user_kind):
    options = dict(USER_KINDS[user_kind])
    if user_kind == "teacher_supervisor":
        options["email"] = "encadrant@tests.mnemia.org"
    user = make_user(pg_session, **options)
    expected = STAFF_SEES if user_kind in STAFF_USERS else NON_STAFF_SEES
    assert visible_kinds(pg_session, catalogue, user) == expected


def test_staff_detection_follows_role_inheritance_and_activity(pg_session):
    assert is_staff(make_user(pg_session, ("admin_staff",)))
    assert is_staff(make_user(pg_session, ("administrator",)))
    assert is_staff(make_user(pg_session, ("super_admin",)))
    assert not is_staff(make_user(pg_session, ("student", "teacher")))
    assert not is_staff(make_user(pg_session, (), inactive_roles=("admin_staff",)))


def test_embargo_day_itself_is_still_hidden_and_next_day_is_visible(pg_session, catalogue):
    student = make_user(pg_session, ("student",))
    rows_today = visible_kinds(pg_session, catalogue, student)
    assert "embargo_today" not in rows_today
    tomorrow = TODAY + timedelta(days=1)
    rows = pg_session.scalars(select(Memory.id).where(visible_memory_condition(student, tomorrow))).all()
    assert "embargo_today" in {catalogue[row] for row in rows}


def test_local_today_uses_the_cameroon_calendar_day():
    # 23:30 UTC le 16 : il est déjà 00:30 le 17 à Douala (UTC+1).
    assert local_today(datetime(2026, 12, 16, 23, 30, tzinfo=UTC)) == date(2026, 12, 17)
    assert local_today(datetime(2026, 12, 16, 22, 59, tzinfo=UTC)) == date(2026, 12, 16)
