"""Announcement visibility, publishing and read tracking."""

from typing import Any

from sqlalchemy import or_
from sqlmodel import select

from app.database.core import SessionLocal
from app.exception import errors
from app.modules.event_bus.events import publish
from app.utils.datetime import now

from .models import Announcement, AnnouncementPublic, AnnouncementRead

SCOPE_TYPES = {"all", "department", "users"}


def _validate_scope(scope_type: str, scope_ids: list[int]) -> None:
    if scope_type not in SCOPE_TYPES:
        raise errors.BadRequestError(
            msg=f"scope_type must be one of {sorted(SCOPE_TYPES)}"
        )
    if scope_type != "all" and not scope_ids:
        raise errors.BadRequestError(
            msg="scope_ids is required unless scope_type is 'all'"
        )


def _visible_statement(user: Any):
    return (
        select(Announcement)
        .where(Announcement.expiry_at.is_(None))
        .where(
            or_(
                Announcement.scope_type == "all",
                # JSON membership is checked in Python below for portability;
                # department/user scopes are loaded and filtered explicitly.
                Announcement.scope_type.in_(["department", "users"]),
            )
        )
    )


def _is_visible(row: Announcement, user: Any) -> bool:
    if row.scope_type == "all":
        return True
    scope_ids = row.scope_ids or []
    if row.scope_type == "department":
        return user.department_id is not None and user.department_id in scope_ids
    return user.id in scope_ids


def _public(row: Announcement, read_ids: set[int]) -> AnnouncementPublic:
    return AnnouncementPublic(
        **row.model_dump(exclude={"read"}), read=row.id in read_ids
    )


async def list_mine(user: Any) -> list[AnnouncementPublic]:
    """Announcements visible to ``user``, pinned first, newest first."""
    read_ids: set[int] = set()
    async with SessionLocal() as session:
        rows = (
            await session.scalars(
                _visible_statement(user).order_by(
                    Announcement.pinned.desc(), Announcement.created_at.desc()
                )
            )
        ).all()
        read_ids = set(
            (
                await session.scalars(
                    select(AnnouncementRead.announcement_id).where(
                        AnnouncementRead.user_id == user.id
                    )
                )
            ).all()
        )
    return [_public(row, read_ids) for row in rows if _is_visible(row, user)]


async def unread_count(user: Any) -> int:
    """Visible announcements the user has not opened yet."""
    mine = await list_mine(user)
    return sum(1 for item in mine if not item.read)


async def mark_read(user: Any, announcement_id: int) -> None:
    """Record that ``user`` opened the announcement (idempotent)."""
    async with SessionLocal() as session:
        row = await session.get(Announcement, announcement_id)
        if row is None or row.expiry_at is not None or not _is_visible(row, user):
            raise errors.NotFoundError(msg="Announcement not found")
        existing = await session.scalar(
            select(AnnouncementRead).where(
                AnnouncementRead.announcement_id == announcement_id,
                AnnouncementRead.user_id == user.id,
            )
        )
        if existing is None:
            session.add(
                AnnouncementRead(
                    announcement_id=announcement_id,
                    user_id=user.id,
                    read_at=now(),
                )
            )
            await session.commit()


async def list_all() -> list[AnnouncementPublic]:
    """Every live announcement for the admin console."""
    async with SessionLocal() as session:
        rows = (
            await session.scalars(
                select(Announcement)
                .where(Announcement.expiry_at.is_(None))
                .order_by(Announcement.pinned.desc(), Announcement.created_at.desc())
            )
        ).all()
    return [_public(row, set()) for row in rows]


async def create_announcement(user: Any, payload: Any) -> Announcement:
    """Persist an announcement and publish ``announcement.published``."""
    _validate_scope(payload.scope_type, payload.scope_ids or [])
    row = Announcement(**payload.model_dump(), publisher_id=user.id)
    async with SessionLocal() as session:
        session.add(row)
        await session.flush()
        await publish(
            "announcement.published",
            entity="announcement",
            entity_id=row.id,
            payload={
                "title": row.title,
                "scope_type": row.scope_type,
                "scope_ids": row.scope_ids,
            },
            session=session,
        )
        await session.commit()
        await session.refresh(row)
    return row


async def update_announcement(announcement_id: int, payload: Any) -> Announcement:
    """Patch title/body/pinning/scope of a live announcement."""
    async with SessionLocal() as session:
        row = await session.get(Announcement, announcement_id)
        if row is None or row.expiry_at is not None:
            raise errors.NotFoundError(msg="Announcement not found")
        changes = payload.model_dump(exclude_unset=True)
        scope_type = changes.get("scope_type", row.scope_type)
        scope_ids = changes.get("scope_ids", row.scope_ids)
        _validate_scope(scope_type, scope_ids or [])
        for key, value in changes.items():
            setattr(row, key, value)
        await session.commit()
        await session.refresh(row)
    return row


async def delete_announcement(announcement_id: int) -> None:
    """Soft-delete an announcement."""
    async with SessionLocal() as session:
        row = await session.get(Announcement, announcement_id)
        if row is None or row.expiry_at is not None:
            raise errors.NotFoundError(msg="Announcement not found")
        row.expiry_at = now()
        await session.commit()
