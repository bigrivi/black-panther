"""P5-1: transactional outbox, dispatcher and admin routes."""

import asyncio

import pytest
from sqlalchemy import delete, select, update

from app.database.core import SessionLocal
from app.modules.event_bus.dispatcher import EventDispatcher, purge_done
from app.modules.event_bus.events import publish
from app.modules.event_bus.models import (
    STATUS_DONE,
    STATUS_FAILED,
    STATUS_PENDING,
    EventOutbox,
)
from app.modules.event_bus.subscribers import on_event

pytestmark = pytest.mark.integration


async def _clear() -> None:
    async with SessionLocal() as session:
        await session.execute(delete(EventOutbox))
        await session.commit()


@pytest.fixture(autouse=True)
async def _empty_outbox(_database):
    await _clear()
    yield
    await _clear()


async def _rows(event_type: str) -> list[EventOutbox]:
    async with SessionLocal() as session:
        return list(
            await session.scalars(
                select(EventOutbox).where(EventOutbox.event_type == event_type)
            )
        )


async def _publish(event_type: str, payload: dict | None = None) -> int:
    async with SessionLocal() as session:
        await publish(
            event_type,
            entity="toy",
            entity_id=1,
            payload=payload or {},
            session=session,
        )
        await session.commit()
    rows = await _rows(event_type)
    return max(row.id for row in rows)


async def test_rollback_discards_the_event(_database):
    async with SessionLocal() as session:
        await publish("test.rollback", payload={"a": 1}, session=session)
        await session.rollback()

    assert await _rows("test.rollback") == []

    await _publish("test.rollback", {"a": 1})
    assert len(await _rows("test.rollback")) == 1


async def test_dispatcher_delivers_once_and_marks_done(_database):
    seen: list[int] = []

    @on_event("test.once")
    async def handler(event):
        seen.append(event.id)

    event_id = await _publish("test.once")

    delivered = await EventDispatcher().run_once()

    assert delivered == 1
    assert seen == [event_id]
    rows = await _rows("test.once")
    assert rows[0].status == STATUS_DONE
    assert rows[0].attempts == 0


async def test_handler_failures_retry_then_fail(_database, monkeypatch):
    from app.modules.event_bus import dispatcher as dispatcher_module

    monkeypatch.setattr(dispatcher_module.settings, "EVENT_MAX_ATTEMPTS", 2)
    monkeypatch.setattr(dispatcher_module.settings, "EVENT_RETRY_BASE_SECONDS", 0)
    attempts: list[int] = []

    @on_event("test.failing")
    async def handler(event):
        attempts.append(event.id)
        raise RuntimeError("boom")

    await _publish("test.failing")
    runner = EventDispatcher()

    assert await runner.run_once() == 1
    rows = await _rows("test.failing")
    assert rows[0].status == STATUS_PENDING
    assert rows[0].attempts == 1
    assert "boom" in (rows[0].last_error or "")

    assert await runner.run_once() == 1
    rows = await _rows("test.failing")
    assert rows[0].status == STATUS_FAILED
    assert rows[0].attempts == 2
    assert len(attempts) == 2


async def test_two_dispatchers_claim_different_events(_database):
    seen: list[int] = []
    lock = asyncio.Lock()

    @on_event("test.concurrent")
    async def handler(event):
        async with lock:
            seen.append(event.id)

    first = await _publish("test.concurrent")
    second = await _publish("test.concurrent")

    await asyncio.gather(
        EventDispatcher().run_once(limit=1),
        EventDispatcher().run_once(limit=1),
    )

    assert sorted(seen) == sorted([first, second])
    assert {row.status for row in await _rows("test.concurrent")} == {STATUS_DONE}


async def test_payload_masks_sensitive_keys(_database):
    await _publish("test.masked", {"password": "secret", "name": "visible"})

    row = (await _rows("test.masked"))[0]
    assert row.payload == {"password": "***", "name": "visible"}


async def test_audited_write_emits_an_entity_event(_database):
    from app.modules.position.models import Position

    async with SessionLocal() as session:
        session.add(Position(name="evt-position", code="evt-position"))
        await session.commit()

    rows = await _rows("position.created")
    assert len(rows) == 1
    assert rows[0].entity == "position"
    assert {change["field"] for change in rows[0].payload["changes"]} >= {"name"}


async def test_retention_removes_only_old_delivered_events(_database):
    from datetime import datetime, timedelta

    moment = datetime(2026, 11, 21, 12, 0, 0)
    async with SessionLocal() as session:
        session.add(
            EventOutbox(
                event_type="test.old",
                status=STATUS_DONE,
                created_at=moment - timedelta(days=30),
                next_attempt_at=moment - timedelta(days=30),
            )
        )
        session.add(
            EventOutbox(
                event_type="test.fresh",
                status=STATUS_DONE,
                created_at=moment - timedelta(days=1),
                next_attempt_at=moment - timedelta(days=1),
            )
        )
        session.add(
            EventOutbox(
                event_type="test.pending",
                status=STATUS_PENDING,
                created_at=moment - timedelta(days=30),
                next_attempt_at=moment,
            )
        )
        await session.commit()

    assert await purge_done(days=7, moment=moment) == 1
    assert [row.event_type for row in await _rows("test.old")] == []
    assert len(await _rows("test.fresh")) == 1
    assert len(await _rows("test.pending")) == 1


async def test_manual_retry_requires_failed_state(client, make_user, login):
    await make_user("evt-retry", "evt-retry-pass", ["event:retry"])
    response, headers = await login("evt-retry", "evt-retry-pass")
    assert response.status_code == 200, response.text

    event_id = await _publish("test.retry")

    rejected = await client.post(f"/api/event_outbox/{event_id}/retry", headers=headers)
    assert rejected.status_code == 400, rejected.text

    async with SessionLocal() as session:
        await session.execute(
            update(EventOutbox)
            .where(EventOutbox.id == event_id)
            .values(status=STATUS_FAILED, attempts=3)
        )
        await session.commit()

    retried = await client.post(f"/api/event_outbox/{event_id}/retry", headers=headers)
    assert retried.status_code == 200, retried.text
    assert retried.json()["data"]["status"] == STATUS_PENDING
    assert retried.json()["data"]["attempts"] == 0


async def test_list_requires_event_list_permission(client, make_user, login):
    await make_user("evt-none", "evt-none-pass", ["toy:list"])
    _, denied = await login("evt-none", "evt-none-pass")
    forbidden = await client.get("/api/event_outbox", headers=denied)
    assert forbidden.status_code == 403, forbidden.text

    await make_user("evt-list", "evt-list-pass", ["event:list"])
    _, allowed = await login("evt-list", "evt-list-pass")
    listed = await client.get("/api/event_outbox", headers=allowed)
    assert listed.status_code == 200, listed.text
