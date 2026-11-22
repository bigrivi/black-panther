"""Dashboard widgets (P5-8)."""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers the tables
from .seed import seed_default_dashboard

module = ModuleSpec(
    name="dashboard",
    version="1.0.0",
    permissions=(
        ("dashboard", "list"),
        ("dashboard", "show"),
        ("dashboard", "create"),
        ("dashboard", "edit"),
        ("dashboard", "delete"),
        ("dashboard", "manage_default"),
    ),
    seed=seed_default_dashboard,
)
