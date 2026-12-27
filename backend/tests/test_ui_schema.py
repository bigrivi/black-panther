"""P2-1: the UI schema contract is snapshotted for the example module.

Any change to the contract must be an explicit edit of the snapshot files, so
an accidental shape change cannot slip through a refactor.

Run with ``UPDATE_SNAPSHOTS=1`` to rewrite them after an intentional change.
"""

import json
import os
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

SNAPSHOT_DIR = Path(__file__).parent / "snapshots"


def assert_snapshot(name: str, payload: dict) -> None:
    """Compare ``payload`` with ``tests/snapshots/<name>.json``."""
    path = SNAPSHOT_DIR / f"{name}.json"
    text = json.dumps(payload, indent=2, ensure_ascii=False, sort_keys=True)
    if os.environ.get("UPDATE_SNAPSHOTS") == "1" or not path.is_file():
        SNAPSHOT_DIR.mkdir(exist_ok=True)
        path.write_text(text + "\n", encoding="utf-8")
        if os.environ.get("UPDATE_SNAPSHOTS") != "1":
            pytest.fail(f"snapshot {path.name} was missing and has been written")
    assert json.loads(path.read_text(encoding="utf-8")) == payload


@pytest.fixture(scope="module")
def toy_schemas():
    import main  # noqa: F401  registers the routers
    from app.modules.schema.api import get_module_ui_schema

    return {
        kind: get_module_ui_schema("toy", kind) for kind in ("list", "create", "edit")
    }


@pytest.mark.parametrize("kind", ["list", "create", "edit"])
def test_toy_ui_schema_snapshot(toy_schemas, kind):
    assert_snapshot(f"toy_{kind}", toy_schemas[kind])


def test_ui_schema_is_camel_case_and_complete(toy_schemas):
    field = toy_schemas["list"]["fields"][0]
    assert set(field) == {
        "name",
        "type",
        "label",
        "labelKey",
        "description",
        "required",
        "default",
        "readOnly",
        "hideInList",
        "exportable",
        "searchable",
        "sensitive",
        "visibleWhen",
        "priority",
        "options",
        "reference",
        "searchKey",
        "validation",
        "item",
    }
    assert toy_schemas["list"]["version"] == 1
    assert toy_schemas["list"]["module"] == "toy"


def test_nested_model_fields_are_nested_not_flattened(toy_schemas):
    details = next(f for f in toy_schemas["create"]["fields"] if f["name"] == "details")
    assert details["type"] == "listTable"
    names = {f["name"] for f in details["item"]["fields"]}
    assert {"text1", "switch1", "select1"} <= names


def test_reference_field_keeps_search_key(toy_schemas):
    department = next(
        f for f in toy_schemas["list"]["fields"] if f["name"] == "department"
    )
    assert department["reference"] == "department"
    assert department["searchKey"] == "department_id"


def test_visible_when_and_matches_are_emitted():
    """Field(visible_when=/matches=) surface in the schema contract."""
    from datetime import time as dt_time

    from sqlmodel import SQLModel

    from app.common.model.field import Field
    from app.modules.schema.ui_schema import build_ui_schema

    class Probe(SQLModel):
        kind: str = Field(default="a")
        detail: str | None = Field(
            default=None, visible_when={"field": "kind", "equals": "b"}
        )
        password: str = Field(default="")
        confirm: str = Field(default="", matches="password")
        at: dt_time | None = Field(default=None)

    schema = build_ui_schema(Probe, "create", "probe")
    by_name = {field["name"]: field for field in schema["fields"]}
    assert by_name["detail"]["visibleWhen"] == {"field": "kind", "equals": "b"}
    assert by_name["confirm"]["validation"]["matches"] == "password"
    assert by_name["kind"]["visibleWhen"] is None
    assert by_name["at"]["type"] == "time"
