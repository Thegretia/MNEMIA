"""Authenticated API for listing and marking personal notifications as read."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from backend.api.dependencies import CurrentUser
from backend.db.models.audit import Notification
from backend.db.session import get_db
from backend.schemas.notifications import (
    MarkAllNotificationsRead,
    NotificationPage,
    NotificationRead,
    notification_read,
)


router = APIRouter(prefix="/notifications", tags=["Notifications"])
DbSession = Annotated[Session, Depends(get_db)]


@router.get(
    "",
    response_model=NotificationPage,
    summary="Lister mes notifications",
    description="Ne retourne que les notifications du compte connecté, de la plus récente à la plus ancienne.",
)
def list_notifications(
    user: CurrentUser,
    session: DbSession,
    unread_only: Annotated[bool, Query(description="Ne garder que les notifications non lues.")] = False,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> NotificationPage:
    owner_filter = Notification.user_id == user.id
    unread_count = session.scalar(
        select(func.count(Notification.id)).where(
            owner_filter,
            Notification.read_at.is_(None),
        )
    ) or 0
    query = select(Notification).where(owner_filter)
    if unread_only:
        query = query.where(Notification.read_at.is_(None))
    count_query = select(func.count(Notification.id)).where(owner_filter)
    if unread_only:
        count_query = count_query.where(Notification.read_at.is_(None))
    total = session.scalar(count_query) or 0
    rows = session.scalars(
        query.order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return NotificationPage(
        items=[notification_read(item) for item in rows],
        total=total,
        unread_count=unread_count,
        page=page,
        page_size=page_size,
    )


@router.patch(
    "/read-all",
    response_model=MarkAllNotificationsRead,
    summary="Marquer toutes mes notifications comme lues",
)
def mark_all_notifications_read(user: CurrentUser, session: DbSession) -> MarkAllNotificationsRead:
    result = session.execute(
        update(Notification)
        .where(Notification.user_id == user.id, Notification.read_at.is_(None))
        .values(read_at=datetime.now(UTC))
    )
    session.commit()
    return MarkAllNotificationsRead(updated_count=result.rowcount or 0)


@router.patch(
    "/{notification_id}/read",
    response_model=NotificationRead,
    summary="Marquer une notification comme lue",
    responses={404: {"description": "Notification introuvable pour ce compte."}},
)
def mark_notification_read(
    notification_id: UUID, user: CurrentUser, session: DbSession
) -> NotificationRead:
    notification = session.scalar(
        select(Notification)
        .where(Notification.id == notification_id, Notification.user_id == user.id)
        .with_for_update()
    )
    if notification is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Notification introuvable.")
    if notification.read_at is None:
        notification.read_at = datetime.now(UTC)
        session.commit()
        session.refresh(notification)
    return notification_read(notification)
