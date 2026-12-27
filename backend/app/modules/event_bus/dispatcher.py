"""Background dispatcher for the event outbox (P5-1).

Claiming uses ``SELECT ... FOR UPDATE SKIP LOCKED`` so several app instances can
run side by side. Delivery is at least once; handlers must be idempotent.
Rows whose lease expired (crashed process) become claimable again.
"""

from __future__ import annotations

import asyncio
import os
import socket
import uuid
from datetime import datetime, timedelta

from sqlalchemy import and_, delete, or_
from sqlalchemy.future import select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions import logger
from app.utils.datetime import now

from .models import (
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_PENDING,
    STATUS_PROCESSING,
    EventOutbox,
)
from .subscribers import Event, dispatch

MAX_BACKOFF_SECONDS = 300


def _worker_id() -> str:
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


def _event(row: EventOutbox) -> Event:
    return Event(
        id=row.id,
        event_type=row.event_type,
        entity=row.entity,
        entity_id=row.entity_id,
        payload=row.payload or {},
        actor_id=row.actor_id,
        actor_type=row.actor_type,
        trace_id=row.trace_id,
        attempts=row.attempts,
        created_at=row.created_at,
    )


def retry_delay(attempts: int) -> timedelta:
    """Exponential backoff after ``attempts`` failures."""
    seconds = settings.EVENT_RETRY_BASE_SECONDS * (2 ** max(attempts - 1, 0))
    return timedelta(seconds=min(seconds, MAX_BACKOFF_SECONDS))


async def claim_due(limit: int, worker: str) -> list[Event]:
    """Lease up to ``limit`` due events and return them for dispatch."""
    timestamp = now()
    lease_until = timestamp + timedelta(seconds=settings.EVENT_LOCK_SECONDS)
    async with SessionLocal() as session:
        statement = (
            select(EventOutbox)
            .where(
                or_(
                    and_(
                        EventOutbox.status == STATUS_PENDING,
                        EventOutbox.next_attempt_at <= timestamp,
                    ),
                    and_(
                        EventOutbox.status == STATUS_PROCESSING,
                        EventOutbox.locked_until < timestamp,
                    ),
                )
            )
            .order_by(EventOutbox.id)
            .limit(limit)
        )
        if session.bind.dialect.name != "sqlite":
            statement = statement.with_for_update(skip_locked=True)
        rows = list(await session.scalars(statement))
        events = []
        for row in rows:
            row.status = STATUS_PROCESSING
            row.locked_by = worker
            row.locked_until = lease_until
            events.append(_event(row))
        await session.commit()
    return events


async def _finish(event_id: int, error: str | None) -> None:
    async with SessionLocal() as session:
        row = await session.get(EventOutbox, event_id)
        if row is None:
            return
        row.locked_by = None
        row.locked_until = None
        if error is None:
            row.status = STATUS_DONE
            row.last_error = None
        else:
            row.attempts += 1
            row.last_error = error[:2000]
            if row.attempts >= settings.EVENT_MAX_ATTEMPTS:
                row.status = STATUS_FAILED
            else:
                row.status = STATUS_PENDING
                row.next_attempt_at = now() + retry_delay(row.attempts)
        await session.commit()


class EventDispatcher:
    """Polls the outbox and delivers each event to its handlers."""

    def __init__(self) -> None:
        self._worker = _worker_id()
        self._task: asyncio.Task | None = None

    async def start(self) -> None:
        """Start the polling loop when enabled (idempotent)."""
        if not settings.EVENT_DISPATCHER_ENABLED or self._task is not None:
            return
        self._task = asyncio.create_task(self._loop())
        logger.info("Event dispatcher started")

    async def stop(self) -> None:
        """Cancel the polling loop and wait for it to finish."""
        if self._task is None:
            return
        self._task.cancel()
        try:
            await self._task
        except asyncio.CancelledError:
            pass
        self._task = None

    async def run_once(self, limit: int | None = None) -> int:
        """Deliver one batch; returns how many events were claimed."""
        events = await claim_due(limit or settings.EVENT_BATCH_SIZE, self._worker)
        for event in events:
            try:
                await dispatch(event)
            except Exception as exc:  # noqa: BLE001 - failure is persisted, not raised
                await _finish(event.id, str(exc) or type(exc).__name__)
            else:
                await _finish(event.id, None)
        return len(events)

    async def _loop(self) -> None:
        while True:
            try:
                processed = await self.run_once()
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - keep the loop alive
                logger.error(f"Event dispatcher batch failed: {exc}")
                processed = 0
            await asyncio.sleep(0.05 if processed else settings.EVENT_POLL_SECONDS)


event_dispatcher = EventDispatcher()


async def purge_done(
    *,
    days: int | None = None,
    moment: datetime | None = None,
) -> int:
    """Delete delivered events older than the retention window.

    Args:
        days: Override for ``EVENT_RETENTION_DAYS``; ``<= 0`` keeps everything.
        moment: Injectable "now" for tests.

    Returns:
        Number of removed rows.
    """
    retention = settings.EVENT_RETENTION_DAYS if days is None else days
    if retention <= 0:
        return 0
    cutoff = (moment or now()) - timedelta(days=retention)
    async with SessionLocal() as session:
        result = await session.execute(
            delete(EventOutbox).where(
                EventOutbox.status == STATUS_DONE,
                EventOutbox.created_at < cutoff,
            )
        )
        await session.commit()
        return result.rowcount or 0


__all__ = [
    "EventDispatcher",
    "claim_due",
    "event_dispatcher",
    "purge_done",
    "retry_delay",
]
