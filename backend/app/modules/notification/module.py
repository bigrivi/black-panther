"""Notification centre (P5-6)."""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers the notification tables

module = ModuleSpec(name="notification", version="1.0.0")
