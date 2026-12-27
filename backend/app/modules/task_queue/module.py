"""Background task queue (P5-2)."""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers sys_task

module = ModuleSpec(
    name="task_queue",
    version="1.0.0",
    permissions=(
        ("task", "list"),
        ("task", "list_all"),
        ("task", "cancel_all"),
    ),
)
