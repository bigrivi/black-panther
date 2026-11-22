"""Runtime context handed to a running task (P5-2)."""

from __future__ import annotations

import asyncio
from functools import partial
from typing import Any, Callable

from sqlalchemy import update

from app.database.core import SessionLocal

from .models import Task


class TaskCanceled(Exception):
    """Raised by a task when it observed a cancellation request."""


class TaskContext:
    """Progress, cancellation and helpers for one task run.

    ``cancel_requested`` is refreshed by the worker's lease renewal task, so a
    long running loop sees a cancellation within a few seconds without awaiting
    a database read on every iteration.
    """

    def __init__(self, task_id: int, *, loop: asyncio.AbstractEventLoop) -> None:
        self.task_id = task_id
        self._loop = loop
        self._cancelled = False

    def cancel_requested(self) -> bool:
        """Whether a cancellation was requested (checked by the worker)."""
        return self._cancelled

    def mark_cancelled(self) -> None:
        """Set by the worker when the database flag says canceled."""
        self._cancelled = True

    async def progress(self, value: int, message: str | None = None) -> None:
        """Persist progress (0-100) and an optional message."""
        clamped = max(0, min(100, int(value)))
        async with SessionLocal() as session:
            await session.execute(
                update(Task)
                .where(Task.id == self.task_id)
                .values(progress=clamped, message=message)
            )
            await session.commit()

    def progress_threadsafe(self, value: int, message: str | None = None) -> None:
        """``progress`` for code running in an executor thread."""
        asyncio.run_coroutine_threadsafe(self.progress(value, message), self._loop)

    async def run_blocking(self, func: Callable[..., Any], *args: Any) -> Any:
        """Run a blocking call in the default executor (CPU or library work)."""
        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(None, partial(func, *args))

    async def save_result(self, data: bytes, extension: str) -> dict[str, Any]:
        """Store a result file through the storage abstraction.

        Args:
            data: File contents.
            extension: Lowercase extension without the dot.

        Returns:
            The ``result`` payload: ``file_key``, ``file_name``, ``extension``.
        """
        from app.extensions.file_storage import get_storage

        key = await get_storage().save(data, extension)
        return {
            "file_key": key,
            "file_name": f"{self.task_id}.{extension}",
            "extension": extension,
        }


__all__ = ["TaskCanceled", "TaskContext"]
