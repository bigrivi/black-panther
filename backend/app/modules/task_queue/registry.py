"""Task registry and ``@task`` decorator (P5-2)."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel

from .context import TaskContext

TaskFunc = Callable[[TaskContext, Any], Awaitable[Any]]


@dataclass(frozen=True)
class TaskDefinition:
    name: str
    func: TaskFunc
    params_model: type[BaseModel] | None
    max_attempts: int
    timeout: float


_definitions: dict[str, TaskDefinition] = {}


def task(
    name: str,
    *,
    params_model: type[BaseModel] | None = None,
    max_attempts: int = 1,
    timeout: float = 1800,
):
    """Register an async task implementation.

    Args:
        name: Stable task type stored on queued rows.
        params_model: Pydantic model that validates ``params`` at enqueue time.
        max_attempts: Total starts allowed before the task is marked failed.
        timeout: Seconds before the running task is canceled and failed.

    Returns:
        The decorator that registers the function.
    """

    def decorator(func: TaskFunc) -> TaskFunc:
        if name in _definitions:
            raise ValueError(f"task {name!r} is already registered")
        _definitions[name] = TaskDefinition(
            name=name,
            func=func,
            params_model=params_model,
            max_attempts=max_attempts,
            timeout=timeout,
        )
        return func

    return decorator


def get_definition(name: str) -> TaskDefinition | None:
    """The registered definition for ``name``, if any."""
    return _definitions.get(name)


def registered_tasks() -> dict[str, TaskDefinition]:
    """A copy of the registry, keyed by task type."""
    return dict(_definitions)


__all__ = [
    "TaskDefinition",
    "get_definition",
    "registered_tasks",
    "task",
]
