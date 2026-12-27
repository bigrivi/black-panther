"""P5-2: task queue, worker, cancellation and result download."""

import asyncio
import time
from datetime import timedelta

import pytest
from pydantic import BaseModel
from sqlalchemy import delete

from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception.errors import TooManyRequestsError
from app.modules.task_queue.context import TaskCanceled
from app.modules.task_queue.models import (
    STATUS_CANCELED,
    STATUS_FAILED,
    STATUS_QUEUED,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    Task,
)
from app.modules.task_queue.registry import task
from app.modules.task_queue.service import TaskService
from app.modules.task_queue.worker import TaskWorker
from app.utils.datetime import now

pytestmark = pytest.mark.integration

service = TaskService()


class EchoParams(BaseModel):
    value: str


@task("test.echo", params_model=EchoParams)
async def echo(ctx, params):
    await ctx.progress(40, "half way")
    return {"echo": params.value}


@task("test.waiting")
async def waiting(ctx, _params):
    await ctx.progress(30, "waiting")
    await release.wait()
    return {"done": True}


@task("test.cancellable")
async def cancellable(ctx, _params):
    await ctx.progress(10, "started")
    for _ in range(500):
        if ctx.cancel_requested():
            raise TaskCanceled()
        await asyncio.sleep(0.01)
    return {"never": True}


@task("test.always_fails", max_attempts=2)
async def always_fails(ctx, _params):
    raise RuntimeError("nope")


@task("test.blocking")
async def blocking(ctx, _params):
    await ctx.run_blocking(time.sleep, 0.4)
    return {"blocked": True}


@task("test.file")
async def file_task(ctx, _params):
    return await ctx.save_result(b"hello world", "txt")


release = asyncio.Event()


async def _clear() -> None:
    async with SessionLocal() as session:
        await session.execute(delete(Task))
        await session.commit()


@pytest.fixture(autouse=True)
async def _empty_tasks(_database):
    release.clear()
    await _clear()
    yield
    await _clear()


async def _get(task_id: int) -> Task:
    async with SessionLocal() as session:
        return await session.get(Task, task_id)


async def _wait_for_status(task_id: int, statuses: set[str], timeout: float = 5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        task_row = await _get(task_id)
        if task_row and task_row.status in statuses:
            return task_row
        await asyncio.sleep(0.02)
    raise AssertionError(f"task {task_id} did not reach {statuses}")


async def test_enqueue_and_worker_succeed(_database):
    queued = await service.enqueue("test.echo", {"value": "hi"}, created_by=1)
    assert queued.status == STATUS_QUEUED

    assert await TaskWorker().run_once() == 1

    row = await _get(queued.id)
    assert row.status == STATUS_SUCCEEDED
    assert row.progress == 100
    assert row.result == {"echo": "hi"}
    assert row.attempts == 1


async def test_progress_is_visible_while_running(_database):
    queued = await service.enqueue("test.waiting", {}, created_by=1)
    runner = asyncio.create_task(TaskWorker().run_once())

    await _wait_for_status(queued.id, {STATUS_RUNNING})
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline and (await _get(queued.id)).progress != 30:
        await asyncio.sleep(0.02)
    assert (await _get(queued.id)).message == "waiting"

    release.set()
    await runner
    assert (await _get(queued.id)).status == STATUS_SUCCEEDED


async def test_cancel_is_cooperative(_database, monkeypatch):
    monkeypatch.setattr(settings, "TASK_LOCK_SECONDS", 3)
    queued = await service.enqueue("test.cancellable", {}, created_by=1)
    runner = asyncio.create_task(TaskWorker().run_once())

    await _wait_for_status(queued.id, {STATUS_RUNNING})
    cancelled = await service.cancel(
        queued.id, user=type("U", (), {"id": 1, "permissions": []})()
    )
    assert cancelled.status == STATUS_RUNNING

    await runner
    row = await _get(queued.id)
    assert row.status == STATUS_CANCELED
    assert row.cancel_requested is True


async def test_expired_lease_is_reclaimed(_database):
    async with SessionLocal() as session:
        row = Task(
            type="test.echo",
            params={"value": "again"},
            status=STATUS_RUNNING,
            attempts=1,
            max_attempts=2,
            locked_by="dead-worker",
            locked_until=now() - timedelta(seconds=30),
        )
        session.add(row)
        await session.commit()
        task_id = row.id

    assert await TaskWorker().run_once() == 1
    row = await _get(task_id)
    assert row.status == STATUS_SUCCEEDED
    assert row.attempts == 2


async def test_failure_retries_then_fails(_database):
    queued = await service.enqueue("test.always_fails", {}, created_by=1)

    await TaskWorker().run_once()
    assert (await _get(queued.id)).status == STATUS_QUEUED

    await TaskWorker().run_once()
    row = await _get(queued.id)
    assert row.status == STATUS_FAILED
    assert "nope" in (row.error or "")


async def test_two_workers_do_not_run_the_same_task(_database):
    first = await service.enqueue("test.echo", {"value": "a"}, created_by=1)
    second = await service.enqueue("test.echo", {"value": "b"}, created_by=1)

    await asyncio.gather(
        TaskWorker().run_once(limit=1),
        TaskWorker().run_once(limit=1),
    )

    rows = [await _get(first.id), await _get(second.id)]
    assert {row.status for row in rows} == {STATUS_SUCCEEDED}
    assert [row.attempts for row in rows] == [1, 1]


async def test_blocking_task_does_not_block_the_loop(_database):
    queued = await service.enqueue("test.blocking", {}, created_by=1)
    runner = asyncio.create_task(TaskWorker().run_once())
    await _wait_for_status(queued.id, {STATUS_RUNNING})

    started = time.monotonic()
    await asyncio.sleep(0.05)
    assert time.monotonic() - started < 0.3

    await runner
    assert (await _get(queued.id)).status == STATUS_SUCCEEDED


async def test_per_user_limit(_database, monkeypatch):
    monkeypatch.setattr(settings, "TASK_PER_USER_LIMIT", 1)
    await service.enqueue("test.echo", {"value": "one"}, created_by=7)

    with pytest.raises(TooManyRequestsError) as caught:
        await service.enqueue("test.echo", {"value": "two"}, created_by=7)
    assert caught.value.code == 429


async def test_api_only_exposes_own_tasks(client, make_user, login):
    alice = await make_user("task-alice", "task-alice-pass", [])
    bob = await make_user("task-bob", "task-bob-pass", [])
    alice_task = await service.enqueue("test.echo", {"value": "a"}, created_by=alice.id)
    bob_task = await service.enqueue("test.echo", {"value": "b"}, created_by=bob.id)

    _, headers = await login("task-alice", "task-alice-pass")

    listed = await client.get("/api/task", headers=headers)
    assert listed.status_code == 200, listed.text
    ids = [item["id"] for item in listed.json()["data"]["items"]]
    assert alice_task.id in ids
    assert bob_task.id not in ids

    denied = await client.get(f"/api/task/{bob_task.id}", headers=headers)
    assert denied.status_code == 404, denied.text

    denied_cancel = await client.post(
        f"/api/task/{bob_task.id}/cancel", headers=headers
    )
    assert denied_cancel.status_code == 404, denied_cancel.text


async def test_result_download_is_owner_only(
    client, make_user, login, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "ATTACHMENT_FILE_FOLDER", str(tmp_path))
    from app.extensions.file_storage import reset_storage

    reset_storage()

    alice = await make_user("task-file", "task-file-pass", [])
    await make_user("task-other", "task-other-pass", [])
    queued = await service.enqueue("test.file", {}, created_by=alice.id)
    await TaskWorker().run_once()

    _, alice_headers = await login("task-file", "task-file-pass")
    downloaded = await client.get(
        f"/api/task/{queued.id}/result", headers=alice_headers
    )
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.content == b"hello world"

    _, bob_headers = await login("task-other", "task-other-pass")
    denied = await client.get(f"/api/task/{queued.id}/result", headers=bob_headers)
    assert denied.status_code == 404, denied.text

    reset_storage()
