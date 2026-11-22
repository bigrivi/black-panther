"""Turn domain events into in-app notifications (P5-6)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlmodel import select as sql_select

from app.database.core import SessionLocal
from app.extensions import logger
from app.modules.event_bus.subscribers import Event, on_event
from app.modules.user.models import User

from .models import (
    CHANNEL_INAPP,
    Notification,
    NotificationDelivery,
    NotificationPreference,
    NotificationRule,
    NotificationTemplate,
)
from .render import render, safe_link


def _match_condition(condition: dict | None, event: Event) -> bool:
    if not condition:
        return True
    field = condition.get("field")
    op = condition.get("op", "eq")
    expected = condition.get("value")
    actual = event.payload.get(field) if field else None
    if field in {"event_type", "entity"}:
        actual = getattr(event, field)
    if op == "eq":
        return actual == expected
    if op == "in":
        return actual in (expected or [])
    return True


async def _recipients(session, rule: NotificationRule, event: Event) -> set[int]:
    spec = rule.recipients or {}
    users = set(int(value) for value in spec.get("users", []) if value)
    roles = [int(value) for value in spec.get("roles", []) if value]
    if roles:
        from app.modules.user.models import UserRoleLink

        users.update(
            await session.scalars(
                sql_select(UserRoleLink.user_id).where(UserRoleLink.role_id.in_(roles))
            )
        )
    for name in spec.get("dynamic") or []:
        if name == "actor":
            if event.actor_id:
                users.add(event.actor_id)
        else:
            value = event.payload.get(name)
            if isinstance(value, int):
                users.add(value)
            elif isinstance(value, list):
                users.update(int(item) for item in value if item)
    return {user for user in users if user is not None}


async def _can_see(session, entity: str | None, user_ids: set[int]) -> set[int]:
    """Keep users holding ``{entity}:show`` when the entity is a CRUD module."""
    if not entity or not user_ids:
        return user_ids
    from better_crud import get_crud_routes

    features = {options.feature for _r, _c, options in get_crud_routes()}
    if entity not in features:
        return user_ids

    from app.common.model.link import RoleActionLink
    from app.modules.user.models import UserRoleLink
    from app.modules.resource.action.models import Action
    from app.modules.resource.models import Resource
    from app.modules.role.models import Role

    rows = await session.scalars(
        select(UserRoleLink.user_id)
        .join(Role, Role.id == UserRoleLink.role_id)
        .join(RoleActionLink, RoleActionLink.role_id == Role.id)
        .join(Action, Action.id == RoleActionLink.action_id)
        .join(Resource, Resource.id == Action.resource_id)
        .where(
            Resource.key == entity,
            Action.name == "show",
            Role.valid_state == True,  # noqa: E712
            or_(Role.expiry_at.is_(None), Role.expiry_at > datetime.now()),
        )
        .distinct()
    )
    allowed = {row for row in rows}
    return user_ids & allowed


async def _in_scope(
    session, entity: str | None, entity_id: int | None, user_ids: set[int]
) -> set[int]:
    """Keep users whose data scope covers the event row.

    ``_can_see`` only proves ``{entity}:show``; a row the user's scope hides must
    not be announced either, or the notification becomes a value oracle.
    """
    if not entity or entity_id is None or not user_ids:
        return user_ids
    from types import SimpleNamespace

    from sqlalchemy.orm import selectinload

    from app.common.security.data_scope import data_scope_condition
    from app.exception import errors
    from app.modules.import_export.columns import module_info

    try:
        model = module_info(entity).entity
    except errors.NotFoundError:
        return user_ids
    if not getattr(model, "__data_scope__", False):
        return user_ids

    owner_field = getattr(model, "__data_scope_owner_field__", "created_by")
    allowed: set[int] = set()
    users = await session.scalars(
        sql_select(User).options(selectinload(User.roles)).where(User.id.in_(user_ids))
    )
    for user in users:
        condition = data_scope_condition(
            model, SimpleNamespace(user=user), owner_field=owner_field
        )
        if condition is None:
            allowed.add(user.id)
            continue
        visible = await session.scalar(
            select(model.id).where(model.id == entity_id, condition)
        )
        if visible is not None:
            allowed.add(user.id)
    return user_ids & allowed


@on_event("*")
async def notify_on_event(event: Event) -> None:
    """Create one in-app notification per matching user (idempotent)."""
    now = datetime.now()
    queued: list[dict[str, Any]] = []
    delivered: list[tuple[int, int, str]] = []
    async with SessionLocal() as session:
        rules = list(
            await session.scalars(
                sql_select(NotificationRule).where(
                    NotificationRule.enabled == True,  # noqa: E712
                    NotificationRule.event_type.in_([event.event_type, "*"]),
                )
            )
        )
        for rule in rules:
            if rule.entity and rule.entity != event.entity:
                continue
            if not _match_condition(rule.condition, event):
                continue
            recipients = await _recipients(session, rule, event)
            recipients = await _can_see(session, event.entity, recipients)
            recipients = await _in_scope(
                session, event.entity, event.entity_id, recipients
            )
            if not recipients:
                continue

            template = await session.scalar(
                sql_select(NotificationTemplate).where(
                    NotificationTemplate.key == rule.template_key,
                    NotificationTemplate.locale == "en",
                    NotificationTemplate.channel == CHANNEL_INAPP,
                )
            )
            if template is None:
                continue
            disabled: set[int] = set()
            if not rule.mandatory:
                disabled = set(
                    await session.scalars(
                        sql_select(NotificationPreference.user_id).where(
                            NotificationPreference.event_type == event.event_type,
                            NotificationPreference.channel == CHANNEL_INAPP,
                            NotificationPreference.enabled == False,  # noqa: E712
                            NotificationPreference.user_id.in_(recipients),
                        )
                    )
                )

            variables = {
                **{key: event.payload.get(key) for key in event.payload},
                "entity": event.entity,
                "entity_id": event.entity_id,
                "event_type": event.event_type,
                "actor.id": event.actor_id,
                "actor.name": None,
            }
            actor = await session.get(User, event.actor_id) if event.actor_id else None
            if actor is not None:
                variables["actor.name"] = actor.login_name
            link = safe_link(event.payload.get("link")) if event.payload else None
            title = render(template.subject, variables)[:200]
            body = render(template.body, variables)[:2000]

            for user_id in sorted(recipients - disabled):
                try:
                    async with session.begin_nested():
                        session.add(
                            NotificationDelivery(
                                event_id=event.id,
                                rule_id=rule.id,
                                user_id=user_id,
                                channel=CHANNEL_INAPP,
                            )
                        )
                        await session.flush()
                        notification = Notification(
                            user_id=user_id,
                            type=event.event_type,
                            title=title,
                            body=body,
                            link=link,
                            entity=event.entity,
                            entity_id=event.entity_id,
                            created_at=now,
                        )
                        session.add(notification)
                        await session.flush()
                        delivered.append((user_id, notification.id, title))
                        for channel in rule.channels or []:
                            if channel == CHANNEL_INAPP:
                                continue
                            session.add(
                                NotificationDelivery(
                                    event_id=event.id,
                                    rule_id=rule.id,
                                    user_id=user_id,
                                    channel=channel,
                                    status="queued",
                                )
                            )
                            queued.append(
                                {
                                    "channel": channel,
                                    "user_id": user_id,
                                    "title": title,
                                    "body": body,
                                    "link": link,
                                    "event_id": event.id,
                                    "rule_id": rule.id,
                                }
                            )
                except IntegrityError:
                    logger.debug(
                        f"notification already delivered for event {event.id} to {user_id}"
                    )
        await session.commit()

    if delivered:
        from app.extensions import redis_client

        for user_id, notification_id, title in delivered:
            await redis_client.publish(
                f"notify:user:{user_id}",
                json.dumps(
                    {"id": notification_id, "title": title},
                    ensure_ascii=False,
                ),
            )

    if queued:
        from app.modules.task_queue.service import TaskService

        service = TaskService()
        for params in queued:
            if params["channel"] == "email":
                user = await _user_email(params["user_id"])
                params["email"] = user
            await service.enqueue(
                "notify.deliver", params, created_by=params["user_id"]
            )


async def _user_email(user_id: int) -> str | None:
    async with SessionLocal() as session:
        user = await session.get(User, user_id)
    return getattr(user, "email", None)


__all__ = ["notify_on_event"]
