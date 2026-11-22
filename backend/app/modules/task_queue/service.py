"""Task queue service: enqueue, read, cancel (P5-2)."""

from __future__ import annotations

from typing import Any

from sqlalchemy import func, select, update

from app.config.settings import settings
from app.database.core import SessionLocal
from app.exception import errors
from app.utils.datetime import now

from .models import (
    ACTIVE_STATUSES,
    STATUS_CANCELED,
    STATUS_QUEUED,
    STATUS_RUNNING,
    Task,
)
from .registry import get_definition


class TaskService:
    """Queue operations; every write goes through this service."""

    async def enqueue(
        self,
        task_type: str,
        params: dict[str, Any] | None = None,
        *,
        created_by: int | None = None,
    ) -> Task:
        """Validate and queue one task.

        Args:
            task_type: A name registered with ``@task``.
            params: Raw parameters, validated by the task's pydantic model.
            created_by: Owner; defaults to the current request's user.

        Returns:
            The queued row.

        Raises:
            BadRequestError: Unknown task type or invalid parameters.
            TooManyRequestsError: The owner already has the maximum active tasks.
        """
        definition = get_definition(task_type)
        if definition is None:
            raise errors.BadRequestError(msg=f"unknown task type {task_type!r}")
        raw = params or {}
        if definition.params_model is not None:
            try:
                validated = definition.params_model.model_validate(raw)
            except Exception as exc:  # pydantic ValidationError
                raise errors.BadRequestError(msg=str(exc)) from exc
            payload = validated.model_dump(mode="json")
        else:
            payload = dict(raw)

        if created_by is None:
            from app.middleware.request_context import get_request

            request = get_request()
            created_by = getattr(getattr(request, "user", None), "id", None)

        async with SessionLocal() as session:
            if created_by is not None:
                active = await session.scalar(
                    select(func.count())
                    .select_from(Task)
                    .where(
                        Task.created_by == created_by,
                        Task.status.in_(ACTIVE_STATUSES),
                    )
                )
                if (active or 0) >= settings.TASK_PER_USER_LIMIT:
                    raise errors.TooManyRequestsError(
                        msg="too many active tasks; wait for one to finish"
                    )
            task = Task(
                type=task_type,
                params=payload,
                created_by=created_by,
                max_attempts=definition.max_attempts,
            )
            session.add(task)
            await session.commit()
            return task

    async def get(self, task_id: int) -> Task:
        """Load a task by id.

        Raises:
            NotFoundError: No such task.
        """
        async with SessionLocal() as session:
            task = await session.get(Task, task_id)
            if task is None:
                raise errors.NotFoundError(msg="Task not found")
            return task

    async def get_for_user(self, task_id: int, *, user: Any) -> Task:
        """Load a task the caller may see (owner, or ``task:list_all``).

        Raises:
            NotFoundError: Missing or owned by someone else.
        """
        task = await self.get(task_id)
        if task.created_by != getattr(user, "id", None) and not _can(
            user, "task:list_all"
        ):
            raise errors.NotFoundError(msg="Task not found")
        return task

    async def list_for_user(
        self,
        *,
        user: Any,
        page: int = 1,
        size: int = 20,
        status: str | None = None,
    ) -> tuple[list[Task], int]:
        """One page of tasks visible to ``user``, newest first."""
        conditions = []
        if not _can(user, "task:list_all"):
            conditions.append(Task.created_by == getattr(user, "id", None))
        if status:
            conditions.append(Task.status == status)
        offset = max(page - 1, 0) * size
        async with SessionLocal() as session:
            total = await session.scalar(
                select(func.count()).select_from(Task).where(*conditions)
            )
            rows = list(
                await session.scalars(
                    select(Task)
                    .where(*conditions)
                    .order_by(Task.created_at.desc(), Task.id.desc())
                    .offset(offset)
                    .limit(size)
                )
            )
        return rows, total or 0

    async def cancel(self, task_id: int, *, user: Any) -> Task:
        """Request cancellation, or mark a queued task canceled at once.

        Raises:
            NotFoundError: Missing or not owned by the caller.
            BadRequestError: The task already finished.
        """
        task = await self.get_for_user(task_id, user=user)
        if task.created_by != getattr(user, "id", None) and not _can(
            user, "task:cancel_all"
        ):
            raise errors.NotFoundError(msg="Task not found")
        if task.status not in ACTIVE_STATUSES:
            raise errors.BadRequestError(msg="Task already finished")

        async with SessionLocal() as session:
            if task.status == STATUS_QUEUED:
                await session.execute(
                    update(Task)
                    .where(Task.id == task_id)
                    .values(
                        status=STATUS_CANCELED,
                        cancel_requested=True,
                        finished_at=now(),
                    )
                )
            else:
                await session.execute(
                    update(Task).where(Task.id == task_id).values(cancel_requested=True)
                )
            await session.commit()
            refreshed = await session.get(Task, task_id)
            return refreshed or task


def _can(user: Any, permission: str) -> bool:
    return permission in (getattr(user, "permissions", None) or [])


__all__ = ["STATUS_RUNNING", "TaskService"]
