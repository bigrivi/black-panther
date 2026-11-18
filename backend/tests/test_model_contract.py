"""P2-2: freeze the database DDL and the DTO JSON schemas.

These snapshots are the safety net for the ``Field`` refactor: the DDL must not
move at all, and the DTO JSON schema may only change where a task changes it on
purpose. Run with ``UPDATE_SNAPSHOTS=1`` to rewrite after an intentional change.
"""

import json
import os
from pathlib import Path

import pytest
from sqlalchemy.dialects import mysql
from sqlalchemy.schema import CreateTable

pytestmark = pytest.mark.unit

SNAPSHOT_DIR = Path(__file__).parent / "snapshots"


def assert_snapshot(name: str, actual: str) -> None:
    """Compare ``actual`` with ``tests/snapshots/<name>`` as exact text."""
    path = SNAPSHOT_DIR / name
    if os.environ.get("UPDATE_SNAPSHOTS") == "1" or not path.is_file():
        SNAPSHOT_DIR.mkdir(exist_ok=True)
        path.write_text(actual, encoding="utf-8")
        if os.environ.get("UPDATE_SNAPSHOTS") != "1":
            pytest.fail(f"snapshot {name} was missing and has been written")
    assert path.read_text(encoding="utf-8") == actual


def dump_ddl() -> str:
    """Render every registered table as MySQL ``CREATE TABLE`` text."""
    import main  # noqa: F401  registers the routers and their models
    from sqlmodel import SQLModel

    dialect = mysql.dialect()
    statements = [
        str(CreateTable(table).compile(dialect=dialect)).strip()
        for table in SQLModel.metadata.sorted_tables
    ]
    return "\n\n".join(statements) + "\n"


def dump_dto_schemas() -> str:
    """Render the pydantic JSON schema of every registered DTO."""
    import main  # noqa: F401
    from app.modules.schema.api import get_crud_options_index

    dump: dict[str, object] = {}
    for feature, options in sorted(get_crud_options_index().items()):
        models = {
            "create": options.dto.create,
            "update": options.dto.update,
            "public": options.serialize.base,
            "list": options.serialize.get_many,
        }
        for kind, model in models.items():
            if model is not None:
                dump[f"{feature}.{kind}"] = model.model_json_schema()
    return json.dumps(dump, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def test_table_ddl_snapshot():
    assert_snapshot("ddl.sql", dump_ddl())


def test_dto_json_schema_snapshot():
    assert_snapshot("dto_schemas.json", dump_dto_schemas())
