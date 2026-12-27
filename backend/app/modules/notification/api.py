"""Notification centre endpoints (P5-6)."""

from __future__ import annotations

from fastapi import APIRouter, Body, Depends, Path, Query, Request
from sqlalchemy import delete, func, update
from sqlmodel import select

from app.common.response import ResponseModel, response_base
from app.config.settings import settings
from app.common.security import AllowAuthenticated, DependsJwtAuth, DependsRBAC
from app.database.core import SessionLocal
from app.exception import errors
from app.utils.datetime import now

from .models import (
    CHANNEL_INAPP,
    Notification,
    NotificationPreference,
    NotificationPublic,
    NotificationUnread,
    PreferenceItem,
)

router = APIRouter()


async def _own_notification(notification_id: int, user_id: int) -> Notification:
    async with SessionLocal() as session:
        row = await session.get(Notification, notification_id)
    if row is None or row.user_id != user_id:
        raise errors.NotFoundError(msg="Notification not found")
    return row


@router.get(
    "",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[dict],
)
async def list_notifications(
    request: Request,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    unread: bool | None = Query(None),
):
    """The caller's notifications, newest first."""
    conditions = [Notification.user_id == request.user.id]
    if unread:
        conditions.append(Notification.read_at.is_(None))
    async with SessionLocal() as session:
        total = await session.scalar(
            select(func.count()).select_from(Notification).where(*conditions)
        )
        rows = list(
            await session.scalars(
                select(Notification)
                .where(*conditions)
                .order_by(Notification.created_at.desc(), Notification.id.desc())
                .offset((page - 1) * size)
                .limit(size)
            )
        )
    return response_base.success(
        data={
            "items": [
                NotificationPublic.model_validate(row, from_attributes=True)
                for row in rows
            ],
            "total": total or 0,
        }
    )


@router.get(
    "/unread_count",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[NotificationUnread],
)
async def unread_count(request: Request):
    """Count of unread notifications for the caller."""
    async with SessionLocal() as session:
        count = await session.scalar(
            select(func.count())
            .select_from(Notification)
            .where(
                Notification.user_id == request.user.id,
                Notification.read_at.is_(None),
            )
        )
    return response_base.success(data=NotificationUnread(unread=count or 0))


@router.post(
    "/{notification_id}/read",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[NotificationPublic],
)
async def mark_read(request: Request, notification_id: int = Path(...)):
    """Mark one notification as read."""
    row = await _own_notification(notification_id, request.user.id)
    async with SessionLocal() as session:
        await session.execute(
            update(Notification)
            .where(Notification.id == notification_id)
            .values(read_at=now())
        )
        await session.commit()
        row = await session.get(Notification, notification_id)
    return response_base.success(
        data=NotificationPublic.model_validate(row, from_attributes=True)
    )


@router.post(
    "/read_all",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def mark_all_read(request: Request):
    """Mark every unread notification of the caller as read."""
    async with SessionLocal() as session:
        await session.execute(
            update(Notification)
            .where(
                Notification.user_id == request.user.id,
                Notification.read_at.is_(None),
            )
            .values(read_at=now())
        )
        await session.commit()
    return response_base.success(data={"read": True})


@router.delete(
    "/{notification_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def delete_notification(request: Request, notification_id: int = Path(...)):
    """Delete one of the caller's notifications."""
    await _own_notification(notification_id, request.user.id)
    async with SessionLocal() as session:
        await session.execute(
            delete(Notification).where(Notification.id == notification_id)
        )
        await session.commit()
    return response_base.success(data={"deleted": True})


@router.get(
    "/preferences",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
    response_model=ResponseModel[list[PreferenceItem]],
)
async def list_preferences(request: Request):
    """Stored channel preferences (missing combinations default to enabled)."""
    async with SessionLocal() as session:
        rows = list(
            await session.scalars(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == request.user.id
                )
            )
        )
    return response_base.success(
        data=[
            PreferenceItem(
                event_type=row.event_type,
                channel=row.channel,
                enabled=row.enabled,
            )
            for row in rows
        ]
    )


@router.put(
    "/preferences",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def save_preferences(
    request: Request, items: list[PreferenceItem] = Body(..., embed=True)
):
    """Upsert preferences; mandatory rules ignore them at delivery time."""
    async with SessionLocal() as session:
        for item in items:
            if item.channel != CHANNEL_INAPP:
                continue
            existing = await session.scalar(
                select(NotificationPreference).where(
                    NotificationPreference.user_id == request.user.id,
                    NotificationPreference.event_type == item.event_type,
                    NotificationPreference.channel == item.channel,
                )
            )
            if existing is None:
                session.add(
                    NotificationPreference(
                        user_id=request.user.id,
                        event_type=item.event_type,
                        channel=item.channel,
                        enabled=item.enabled,
                    )
                )
            else:
                existing.enabled = item.enabled
        await session.commit()
    return response_base.success(data={"saved": True})


# --- channels (P5-6) -------------------------------------------------------

channel_router = APIRouter()


@channel_router.get(
    "",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def list_channels(request: Request):
    from .crypto import mask_config
    from .models import NotificationChannel, NotificationChannelPublic
    from .permissions import require

    require(request.user, "notification_channel:list")
    async with SessionLocal() as session:
        rows = list(await session.scalars(select(NotificationChannel)))
    return response_base.success(
        data=[
            NotificationChannelPublic(
                id=row.id,
                type=row.type,
                name=row.name,
                enabled=row.enabled,
                config=mask_config(row.config or {}),
            )
            for row in rows
        ]
    )


@channel_router.post(
    "",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def create_channel(request: Request, payload: dict = Body(...)):
    from .crypto import encrypt_config
    from .models import NotificationChannel
    from .permissions import require

    require(request.user, "notification_channel:create")
    async with SessionLocal() as session:
        row = NotificationChannel(
            type=payload.get("type", "webhook"),
            name=payload.get("name", "channel"),
            config=encrypt_config(payload.get("config") or {}),
            enabled=bool(payload.get("enabled", True)),
        )
        session.add(row)
        await session.commit()
    return response_base.success(data={"id": row.id})


@channel_router.put(
    "/{channel_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def update_channel(
    request: Request, channel_id: int = Path(...), payload: dict = Body(...)
):
    from .crypto import encrypt_config
    from .models import NotificationChannel
    from .permissions import require

    require(request.user, "notification_channel:edit")
    async with SessionLocal() as session:
        row = await session.get(NotificationChannel, channel_id)
        if row is None:
            raise errors.NotFoundError(msg="Channel not found")
        if "name" in payload:
            row.name = payload["name"]
        if "enabled" in payload:
            row.enabled = bool(payload["enabled"])
        if "config" in payload:
            row.config = encrypt_config(payload["config"] or {})
        await session.commit()
    return response_base.success(data={"id": channel_id})


@channel_router.delete(
    "/{channel_id}",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def delete_channel(request: Request, channel_id: int = Path(...)):
    from .models import NotificationChannel
    from .permissions import require

    require(request.user, "notification_channel:delete")
    async with SessionLocal() as session:
        row = await session.get(NotificationChannel, channel_id)
        if row is None:
            raise errors.NotFoundError(msg="Channel not found")
        await session.delete(row)
        await session.commit()
    return response_base.success(data={"deleted": True})


@channel_router.post(
    "/{channel_id}/test",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def test_channel(request: Request, channel_id: int = Path(...)):
    from .crypto import decrypt_config
    from .models import NotificationChannel
    from .permissions import require
    from app.utils.safe_http import post

    require(request.user, "notification_channel:test")
    async with SessionLocal() as session:
        row = await session.get(NotificationChannel, channel_id)
    if row is None:
        raise errors.NotFoundError(msg="Channel not found")
    config = decrypt_config(row.config or {})
    if row.type == "webhook":
        url = config.get("url")
        if not url:
            raise errors.BadRequestError(msg="webhook channel needs a url")
        try:
            status, text = await post(
                url,
                b'{"test": true}',
                headers={"Content-Type": "application/json"},
            )
        except Exception as exc:  # noqa: BLE001 - surfaced as a bad request
            raise errors.BadRequestError(msg=str(exc)) from exc
        return response_base.success(data={"status": status, "body": text[:200]})
    email = getattr(request.user, "email", None)
    if not email:
        raise errors.BadRequestError(msg="the caller has no email address")
    from app.extensions.email import EmailService

    await EmailService().send(
        to=email, subject="Black Panther test", content="Notification channel test"
    )
    return response_base.success(data={"sent": True})


# --- SSE (P5-6) ------------------------------------------------------------


@router.get(
    "/stream",
    dependencies=[DependsJwtAuth, Depends(AllowAuthenticated()), DependsRBAC],
)
async def notification_stream(request: Request):
    """Server-sent events; polling remains the fallback in the UI."""

    import time
    from uuid import uuid4

    from fastapi.responses import StreamingResponse

    from app.extensions import redis_client

    from .streams import (
        claim_stream,
        control_channel,
        is_closed,
        release_stream,
        stream_limit,
    )

    user_id = request.user.id
    stream_id = uuid4().hex
    if not await claim_stream(user_id, stream_id, stream_limit()):
        raise errors.TooManyRequestsError(msg="too many notification streams")

    from fastapi.security.utils import get_authorization_scheme_param

    _scheme, token = get_authorization_scheme_param(
        request.headers.get("Authorization", "")
    )
    channel = control_channel(user_id)

    async def _still_valid() -> bool:
        from app.common.security.jwt import jwt_authentication
        from app.exception.errors import TokenError
        from app.modules.api_token.auth import pat_authentication

        try:
            if token.startswith(settings.PAT_TOKEN_PREFIX):
                await pat_authentication(token)
            else:
                await jwt_authentication(token)
        except TokenError:
            return False
        return True

    async def events():
        pubsub = redis_client.pubsub()
        await pubsub.subscribe(f"notify:user:{user_id}", channel)
        checked = time.monotonic()
        try:
            if await is_closed(stream_id):
                return
            yield ": connected\n\n"
            while True:
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True, timeout=15
                )
                if message and message.get("data"):
                    if message.get("channel") == channel:
                        if message["data"] == stream_id:
                            return
                    else:
                        yield f"data: {message['data']}\n\n"
                        continue
                if time.monotonic() - checked >= 15:
                    checked = time.monotonic()
                    # Tokens expire and accounts get disabled between frames.
                    if not await _still_valid() or await is_closed(stream_id):
                        return
                if not message:
                    yield ": ping\n\n"
        finally:
            await pubsub.unsubscribe(f"notify:user:{user_id}", channel)
            await pubsub.aclose()
            await release_stream(user_id, stream_id)

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
