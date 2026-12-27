"""Notification retention and per-user cap (P5-6)."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.utils.datetime import now

from .models import Notification

MAX_PER_USER = 1000


async def purge_notifications(
    *, days: int | None = None, moment: datetime | None = None
) -> int:
    """Delete expired rows, then keep at most 1000 per user (oldest read first)."""
    retention = settings.NOTIFICATION_RETENTION_DAYS if days is None else days
    removed = 0
    async with SessionLocal() as session:
        if retention > 0:
            cutoff = (moment or now()) - timedelta(days=retention)
            result = await session.execute(
                delete(Notification).where(Notification.created_at < cutoff)
            )
            removed += result.rowcount or 0

        users = list(await session.scalars(select(Notification.user_id).distinct()))
        for user_id in users:
            total = await session.scalar(
                select(func.count())
                .select_from(Notification)
                .where(Notification.user_id == user_id)
            )
            overflow = (total or 0) - MAX_PER_USER
            if overflow <= 0:
                continue
            ids = list(
                await session.scalars(
                    select(Notification.id)
                    .where(Notification.user_id == user_id)
                    .order_by(
                        Notification.read_at.is_(None),
                        Notification.created_at,
                    )
                    .limit(overflow)
                )
            )
            if ids:
                await session.execute(
                    delete(Notification).where(Notification.id.in_(ids))
                )
                removed += len(ids)
        await session.commit()
    return removed


__all__ = ["purge_notifications"]
