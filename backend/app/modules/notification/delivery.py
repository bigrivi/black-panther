"""Email/Webhook delivery tasks (P5-6)."""

from __future__ import annotations

import json
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import update
from sqlalchemy.future import select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions import redis_client
from app.extensions.email import EmailService
from app.modules.task_queue.context import TaskContext
from app.modules.task_queue.registry import task
from app.utils.safe_http import post

from .crypto import decrypt_config
from .models import NotificationChannel, NotificationDelivery


class DeliverParams(BaseModel):
    channel: str
    user_id: int
    email: str | None = None
    title: str
    body: str
    link: str | None = None
    event_id: int
    rule_id: int


async def _email_allowed(user_id: int) -> bool:
    key = f"notify:email:{user_id}:{datetime.now():%Y%m%d%H}"
    count = await redis_client.incr(key)
    if count == 1:
        await redis_client.expire(key, 3600)
    return count <= settings.NOTIFY_EMAIL_RATE_PER_HOUR


async def _mark(
    event_id: int, rule_id: int, user_id: int, channel: str, error: str | None
) -> None:
    async with SessionLocal() as session:
        await session.execute(
            update(NotificationDelivery)
            .where(
                NotificationDelivery.event_id == event_id,
                NotificationDelivery.rule_id == rule_id,
                NotificationDelivery.user_id == user_id,
                NotificationDelivery.channel == channel,
            )
            .values(
                status="sent" if error is None else "failed",
                last_error=error[:2000] if error else None,
            )
        )
        await session.commit()


@task("notify.deliver", params_model=DeliverParams, max_attempts=3, timeout=60)
async def deliver(ctx: TaskContext, params: DeliverParams) -> dict:
    error: str | None = None
    if params.channel == "email":
        if not params.email:
            error = "recipient has no email address"
        elif not await _email_allowed(params.user_id):
            error = "hourly email limit reached"
        else:
            await EmailService().send(
                to=params.email, subject=params.title, content=params.body
            )
    elif params.channel == "webhook":
        async with SessionLocal() as session:
            channels = list(
                await session.scalars(
                    select(NotificationChannel).where(
                        NotificationChannel.type == "webhook",
                        NotificationChannel.enabled == True,  # noqa: E712
                    )
                )
            )
        if not channels:
            error = "no enabled webhook channel"
        else:
            payload = json.dumps(
                {"title": params.title, "body": params.body, "link": params.link},
                ensure_ascii=False,
            ).encode()
            for channel in channels:
                config = decrypt_config(channel.config or {})
                url = config.get("url")
                if not url:
                    continue
                try:
                    status, _text = await post(
                        url,
                        payload,
                        headers={"Content-Type": "application/json"},
                    )
                    if not 200 <= status < 300:
                        error = f"webhook responded {status}"
                except Exception as exc:  # noqa: BLE001 - reported per channel
                    error = str(exc) or type(exc).__name__
    else:
        error = f"unsupported channel {params.channel!r}"

    await _mark(params.event_id, params.rule_id, params.user_id, params.channel, error)
    if error:
        raise RuntimeError(error)
    return {"channel": params.channel}


__all__ = ["deliver"]
