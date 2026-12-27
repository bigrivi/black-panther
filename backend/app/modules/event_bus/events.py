"""Publish domain events through the transactional outbox (P5-1).

``publish`` writes the row into the caller's session/transaction: rollback
removes the event, commit makes it durable. The dispatcher picks it up later.

``enqueue_sync`` is the bridge used by the audit collector, which runs inside
SQLAlchemy's synchronous flush hooks.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session as SyncSession
from sqlmodel import Session as AsyncSession

from app.middleware.operation_log import mask_operation_args
from app.modules.audit_log.collector import actor_context
from app.utils.datetime import now

from .models import EventOutbox

MAX_EVENT_TYPE_LENGTH = 100


def _values(
    event_type: str,
    *,
    entity: str | None,
    entity_id: int | None,
    payload: dict[str, Any] | None,
    actor_id: int | None,
    actor_type: str | None,
    trace_id: str | None,
) -> dict[str, Any]:
    if not event_type or len(event_type) > MAX_EVENT_TYPE_LENGTH:
        raise ValueError("event_type must be a non-empty string up to 100 chars")
    if payload is None:
        payload = {}
    if not isinstance(payload, dict):
        raise ValueError("payload must be a dictionary")

    timestamp = now()
    context = actor_context()
    return {
        "event_type": event_type,
        "entity": entity,
        "entity_id": entity_id,
        "payload": mask_operation_args(payload),
        "actor_id": actor_id if actor_id is not None else context["actor_id"],
        "actor_type": actor_type or context["actor_type"],
        "trace_id": trace_id if trace_id is not None else context.get("trace_id"),
        "created_at": timestamp,
        "next_attempt_at": timestamp,
    }


async def publish(
    event_type: str,
    *,
    entity: str | None = None,
    entity_id: int | None = None,
    payload: dict[str, Any] | None = None,
    actor_id: int | None = None,
    actor_type: str | None = None,
    trace_id: str | None = None,
    session: AsyncSession | None = None,
) -> None:
    """Add an event to the current transaction.

    Args:
        event_type: Namespaced type such as ``toy.created``.
        entity: Entity/table the event is about.
        entity_id: Primary key of the affected row.
        payload: Event data. Sensitive keys are masked before storage.
        actor_id: Acting user; defaults to the current request's user.
        actor_type: ``human`` / ``agent`` / ``system``.
        trace_id: Request trace id; defaults to the current request's.
        session: Session to write to; defaults to the middleware session.

    Raises:
        ValueError: The event type is empty/too long or the payload is not a dict.
    """
    values = _values(
        event_type,
        entity=entity,
        entity_id=entity_id,
        payload=payload,
        actor_id=actor_id,
        actor_type=actor_type,
        trace_id=trace_id,
    )
    if session is None:
        from app.middleware.fastapi_sqlalchemy import db

        session = db.session
    session.add(EventOutbox(**values))


def enqueue_sync(
    session: SyncSession,
    event_type: str,
    *,
    entity: str | None = None,
    entity_id: int | None = None,
    payload: dict[str, Any] | None = None,
    actor_id: int | None = None,
    actor_type: str | None = None,
    trace_id: str | None = None,
) -> None:
    """Insert an event from a synchronous flush hook (audit collector)."""
    values = _values(
        event_type,
        entity=entity,
        entity_id=entity_id,
        payload=payload,
        actor_id=actor_id,
        actor_type=actor_type,
        trace_id=trace_id,
    )
    session.execute(EventOutbox.__table__.insert().values(**values))


__all__ = ["enqueue_sync", "publish"]
