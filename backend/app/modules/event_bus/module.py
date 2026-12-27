"""Domain event outbox (P5-1)."""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers the outbox table

module = ModuleSpec(
    name="event_bus",
    version="1.0.0",
    permissions=(
        ("event", "list"),
        ("event", "retry"),
    ),
)
