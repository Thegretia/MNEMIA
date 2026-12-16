"""Droits de consultation : **seule** définition de ce qu'un utilisateur peut voir.

Cette fonction est la source unique des droits pour ``/memoires``, ``/references`` et
les compteurs ; elle est écrite pour être réutilisée par les autres lots (export, fiche,
route PDF). Elle produit une condition SQL : les droits s'appliquent dans le ``WHERE``,
jamais après la pagination, sinon ``total`` et les pages fuiraient l'existence de fiches
non autorisées.

Règle :
    personnel (``admin_staff`` ou héritier) : aucune restriction ;
    sinon : publié ET (accès normal OU (embargo ET date d'embargo strictement passée)).
Une fiche confidentielle n'est jamais visible d'un non-personnel.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import ColumnElement, and_, or_, true

from backend.db.models.catalog import Memory
from backend.db.models.identity import User
from backend.domain.enums import AccessLevel, PublicationStatus
from backend.services.roles import effective_role_codes

STAFF_ROLE = "admin_staff"
LOCAL_TIMEZONE = "Africa/Douala"


def local_today(now: datetime | None = None) -> date:
    """Today's date in Cameroon (UTC+1, no DST), the reference for embargo dates."""
    try:
        zone: timezone | ZoneInfo = ZoneInfo(LOCAL_TIMEZONE)
    except ZoneInfoNotFoundError:  # base tzdata absente : le décalage est fixe
        zone = timezone(timedelta(hours=1))
    return (now or datetime.now(UTC)).astimezone(zone).date()


def is_staff(user: User) -> bool:
    return STAFF_ROLE in effective_role_codes(user)


def visible_memory_condition(user: User, today: date) -> ColumnElement[bool]:
    """SQL condition selecting the memories ``user`` may see on ``today``."""
    if is_staff(user):
        return true()
    return and_(
        Memory.publication_status == PublicationStatus.PUBLISHED,
        or_(
            Memory.access_level == AccessLevel.NORMAL,
            and_(
                Memory.access_level == AccessLevel.EMBARGOED,
                Memory.embargo_until.is_not(None),
                Memory.embargo_until < today,
            ),
        ),
    )
