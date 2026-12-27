"""Announcements (RuoYi-style notices)."""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers the announcement tables

module = ModuleSpec(
    name="announcement",
    version="1.0.0",
    permissions=(
        ("announcement", "list"),
        ("announcement", "create"),
        ("announcement", "edit"),
        ("announcement", "delete"),
    ),
)
