"""Default templates and rules, inserted idempotently (P5-6)."""

from __future__ import annotations

from sqlmodel import select

from .models import CHANNEL_INAPP, NotificationRule, NotificationTemplate

TEMPLATES = [
    {
        "key": "task_done",
        "subject": "Task {{ type }} {{ status }}",
        "body": "The background task finished with status {{ status }}.",
    },
    {
        "key": "password_changed",
        "subject": "Your password was changed",
        "body": "If this was not you, contact an administrator immediately.",
    },
    {
        "key": "comment_mention",
        "subject": "You were mentioned",
        "body": "You were mentioned on {{ entity }} #{{ entity_id }}.",
    },
]

RULES = [
    {
        "name": "Task finished",
        "event_type": "task.succeeded",
        "recipients": {"dynamic": ["actor"]},
        "template_key": "task_done",
        "channels": [CHANNEL_INAPP],
        "mandatory": False,
    },
    {
        "name": "Task failed",
        "event_type": "task.failed",
        "recipients": {"dynamic": ["actor"]},
        "template_key": "task_done",
        "channels": [CHANNEL_INAPP],
        "mandatory": False,
    },
    {
        "name": "Password changed",
        "event_type": "auth.password_changed",
        "recipients": {"dynamic": ["recipient_id"]},
        "template_key": "password_changed",
        "channels": [CHANNEL_INAPP, "email"],
        "mandatory": True,
    },
    {
        "name": "Comment mention",
        "event_type": "comment.mentioned",
        "recipients": {"dynamic": ["recipients"]},
        "template_key": "comment_mention",
        "channels": [CHANNEL_INAPP],
        "mandatory": False,
    },
]


async def ensure_defaults(session) -> None:
    """Insert missing default templates and rules."""
    for data in TEMPLATES:
        exists = await session.scalar(
            select(NotificationTemplate).where(
                NotificationTemplate.key == data["key"],
                NotificationTemplate.locale == "en",
                NotificationTemplate.channel == CHANNEL_INAPP,
            )
        )
        if exists is None:
            session.add(
                NotificationTemplate(locale="en", channel=CHANNEL_INAPP, **data)
            )
    for data in RULES:
        exists = await session.scalar(
            select(NotificationRule).where(NotificationRule.name == data["name"])
        )
        if exists is None:
            session.add(NotificationRule(**data))
    await session.commit()


__all__ = ["ensure_defaults"]
