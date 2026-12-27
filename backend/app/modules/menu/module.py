"""Database-driven sidebar menus (RuoYi-style sys_menu)."""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers the sys_menu table
from .seed import seed_menu

module = ModuleSpec(
    name="menu",
    version="1.0.0",
    permissions=(
        ("menu", "list"),
        ("menu", "show"),
        ("menu", "create"),
        ("menu", "edit"),
        ("menu", "delete"),
    ),
    seed=seed_menu,
)
