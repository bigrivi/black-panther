"""Outgoing webhook infrastructure (P4-12).

The module has no routes of its own. Importing its models here is what makes
``main`` register the ``webhook`` / ``webhook_delivery`` tables for Alembic,
``create_all`` and the CLI.
"""

from app.module_spec import ModuleSpec

from . import models  # noqa: F401 - registers the tables

module = ModuleSpec(name="webhook", version="1.0.0")
