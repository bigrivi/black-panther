"""Subscriber registry for domain events (P5-1).

Handlers must be idempotent: delivery is at least once, and an event whose
handler failed is retried (successful handlers run again too).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from app.extensions import logger


@dataclass(frozen=True)
class Event:
    id: int
    event_type: str
    entity: str | None
    entity_id: int | None
    payload: dict[str, Any]
    actor_id: int | None
    actor_type: str
    trace_id: str | None
    attempts: int
    created_at: datetime | None


Handler = Callable[[Event], Awaitable[None]]

_handler_specs: list[tuple[str, str | None, Handler]] = []


def on_event(event_type: str, *, entity: str | None = None):
    """Register a handler for ``event_type`` (``*`` matches every type).

    Args:
        event_type: Exact type such as ``toy.updated``, or ``*``.
        entity: Optional entity filter; omit to receive every entity.

    Returns:
        The decorator that registers the async handler.
    """

    def decorator(handler: Handler) -> Handler:
        _handler_specs.append((event_type, entity, handler))
        return handler

    return decorator


def handlers_for(event: Event) -> list[Handler]:
    """Handlers matching this event, in registration order."""
    return [
        handler
        for event_type, entity, handler in _handler_specs
        if (event_type == "*" or event_type == event.event_type)
        and (entity is None or entity == event.entity)
    ]


class EventHandlingError(Exception):
    """At least one handler failed; the event should be retried."""


async def dispatch(event: Event) -> None:
    """Run every matching handler, isolating failures from each other.

    Args:
        event: The event to deliver.

    Raises:
        EventHandlingError: After all handlers ran, when at least one failed.
            The dispatcher retries the event and records the message.
    """
    failures: list[str] = []
    for handler in handlers_for(event):
        name = getattr(handler, "__qualname__", repr(handler))
        try:
            await handler(event)
        except Exception as exc:  # noqa: BLE001 - one handler must not stop the rest
            logger.error(f"Event handler {name} failed for {event.id}: {exc}")
            failures.append(f"{name}: {exc}")
    if failures:
        raise EventHandlingError("; ".join(failures)[:2000])


__all__ = [
    "Event",
    "EventHandlingError",
    "Handler",
    "dispatch",
    "handlers_for",
    "on_event",
]
