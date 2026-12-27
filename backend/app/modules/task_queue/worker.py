"""Task worker: claim, run, renew the lease, record the outcome (P5-2)."""

from __future__ import annotations

import asyncio
import os
import socket
import uuid
from contextlib import suppress
from dataclasses import dataclass
from datetime import timedelta
from typing import Any

from sqlalchemy import and_, or_, update
from sqlalchemy.future import select

from app.config.settings import settings
from app.database.core import SessionLocal
from app.extensions import logger
from app.modules.event_bus.events import publish
from app.utils.datetime import now

from .context import TaskCanceled, TaskContext
from .models import (
    STATUS_CANCELED,
    STATUS_FAILED,
    STATUS_QUEUED,
    STATUS_RUNNING,
    STATUS_SUCCEEDED,
    Task,
)
from .registry import TaskDefinition, get_definition


def _worker_id() -> str:
    return f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex[:8]}"


@dataclass
class ClaimedTask:
    id: int
    type: str
    params: dict[str, Any]
    attempts: int
    max_attempts: int
    cancel_requested: bool


class TaskWorker:
    """One process-local worker; start several for concurrency."""

    def __init__(self) -> None:
        self.worker_id = _worker_id()
        self._tasks: list[asyncio.Task] = []

    async def claim(self, limit: int) -> list[ClaimedTask]:
        """Lease up to ``limit`` queued (or abandoned) tasks."""
        timestamp = now()
        lease_until = timestamp + timedelta(seconds=settings.TASK_LOCK_SECONDS)
        async with SessionLocal() as session:
            statement = (
                select(Task)
                .where(
                    or_(
                        Task.status == STATUS_QUEUED,
                        and_(
                            Task.status == STATUS_RUNNING,
                            Task.locked_until < timestamp,
                        ),
                    )
                )
                .order_by(Task.id)
                .limit(limit)
            )
            if session.bind.dialect.name != "sqlite":
                statement = statement.with_for_update(skip_locked=True)
            rows = list(await session.scalars(statement))
            claimed: list[ClaimedTask] = []
            for row in rows:
                if row.status == STATUS_RUNNING and row.attempts >= row.max_attempts:
                    row.status = STATUS_FAILED
                    row.error = "lease expired after the last attempt"
                    row.finished_at = timestamp
                    row.locked_by = None
                    row.locked_until = None
                    continue
                row.status = STATUS_RUNNING
                row.attempts += 1
                row.started_at = row.started_at or timestamp
                row.locked_by = self.worker_id
                row.locked_until = lease_until
                row.progress = 0
                row.message = None
                claimed.append(
                    ClaimedTask(
                        id=row.id,
                        type=row.type,
                        params=row.params or {},
                        attempts=row.attempts,
                        max_attempts=row.max_attempts,
                        cancel_requested=row.cancel_requested,
                    )
                )
            await session.commit()
        return claimed

    async def run_once(self, limit: int | None = None) -> int:
        """Claim and run one batch; returns how many tasks were claimed."""
        claimed = await self.claim(limit or settings.TASK_CONCURRENCY)
        for item in claimed:
            await self._run(item)
        return len(claimed)

    async def start(self, concurrency: int | None = None) -> None:
        """Start polling loops in this process (idempotent)."""
        if self._tasks:
            return
        for index in range(concurrency or settings.TASK_CONCURRENCY):
            self._tasks.append(
                asyncio.create_task(self._loop(), name=f"task-worker-{index}")
            )
        logger.info(f"Task worker started with {len(self._tasks)} loop(s)")

    async def stop(self) -> None:
        """Cancel every polling loop."""
        for task in self._tasks:
            task.cancel()
        for task in self._tasks:
            with suppress(asyncio.CancelledError):
                await task
        self._tasks.clear()

    async def _loop(self) -> None:
        while True:
            try:
                processed = await self.run_once(limit=1)
            except asyncio.CancelledError:
                raise
            except Exception as exc:  # noqa: BLE001 - keep polling
                logger.error(f"Task worker loop failed: {exc}")
                processed = 0
            await asyncio.sleep(0.05 if processed else settings.TASK_POLL_SECONDS)

    async def _run(self, item: ClaimedTask) -> None:
        definition = get_definition(item.type)
        if definition is None:
            await self._finish(
                item.id,
                STATUS_FAILED,
                error=f"unknown task type {item.type!r}",
            )
            return
        if item.cancel_requested:
            await self._finish(item.id, STATUS_CANCELED)
            return

        loop = asyncio.get_running_loop()
        context = TaskContext(item.id, loop=loop)
        renewer = asyncio.create_task(self._renew(item.id, context))
        try:
            params = (
                definition.params_model.model_validate(item.params)
                if definition.params_model is not None
                else item.params
            )
            result = await asyncio.wait_for(
                definition.func(context, params),
                timeout=definition.timeout,
            )
        except TaskCanceled:
            await self._finish(item.id, STATUS_CANCELED)
        except TimeoutError:
            await self._finish(
                item.id,
                STATUS_FAILED,
                error=f"timed out after {definition.timeout}s",
            )
        except Exception as exc:  # noqa: BLE001 - the row records the failure
            await self._failed_or_retry(item, definition, exc)
        else:
            await self._finish(item.id, STATUS_SUCCEEDED, result=result)
        finally:
            renewer.cancel()
            with suppress(asyncio.CancelledError):
                await renewer

    async def _renew(self, task_id: int, context: TaskContext) -> None:
        interval = max(1, settings.TASK_LOCK_SECONDS // 3)
        while True:
            await asyncio.sleep(interval)
            async with SessionLocal() as session:
                row = await session.get(Task, task_id)
                if row is None or row.status != STATUS_RUNNING:
                    return
                if row.cancel_requested:
                    context.mark_cancelled()
                await session.execute(
                    update(Task)
                    .where(Task.id == task_id)
                    .values(
                        locked_until=now()
                        + timedelta(seconds=settings.TASK_LOCK_SECONDS)
                    )
                )
                await session.commit()

    async def _failed_or_retry(
        self, item: ClaimedTask, definition: TaskDefinition, exc: Exception
    ) -> None:
        message = f"{type(exc).__name__}: {exc}"
        if item.attempts < min(item.max_attempts, definition.max_attempts):
            await self._finish(item.id, STATUS_QUEUED, error=message, retry=True)
        else:
            await self._finish(item.id, STATUS_FAILED, error=message)

    async def _finish(
        self,
        task_id: int,
        status: str,
        *,
        result: Any = None,
        error: str | None = None,
        retry: bool = False,
    ) -> None:
        timestamp = now()
        async with SessionLocal() as session:
            row = await session.get(Task, task_id)
            if row is None:
                return
            row.status = status
            row.error = error[:4000] if error else None
            row.locked_by = None
            row.locked_until = None
            if status == STATUS_SUCCEEDED:
                row.progress = 100
                row.message = None
                row.result = _jsonable(result)
                row.finished_at = timestamp
            elif retry:
                row.finished_at = None
                row.message = "retrying"
            else:
                row.finished_at = timestamp
            if status in (STATUS_SUCCEEDED, STATUS_FAILED):
                await publish(
                    f"task.{status}",
                    entity="task",
                    entity_id=task_id,
                    payload={
                        "type": row.type,
                        "status": status,
                        "error": row.error,
                    },
                    session=session,
                )
            await session.commit()


def _jsonable(value: Any) -> dict[str, Any] | None:
    if value is None:
        return None
    if isinstance(value, dict):
        return value
    return {"value": str(value)}


task_worker = TaskWorker()

__all__ = ["ClaimedTask", "TaskWorker", "task_worker"]
