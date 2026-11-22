"""P4-10: optional ``module.py`` manifests and their startup hooks."""

import pytest

from app.module_spec import ModuleSpec, module_order

pytestmark = pytest.mark.unit


def test_dependencies_are_ordered_first_without_moving_the_rest():
    specs = {
        "toy": ModuleSpec(name="toy", depends_on=("department", "position")),
    }
    names = ["department", "enum", "position", "toy", "user"]

    assert module_order(specs, names) == names

    # A dependency declared later in the directory order is promoted.
    specs = {"beta": ModuleSpec(name="beta", depends_on=("alpha",))}
    assert module_order(specs, ["beta", "alpha"]) == ["alpha", "beta"]


def test_unknown_dependency_is_rejected():
    specs = {"toy": ModuleSpec(name="toy", depends_on=("missing",))}

    with pytest.raises(ValueError, match="unknown module"):
        module_order(specs, ["toy"])


def test_dependency_cycle_is_rejected():
    specs = {
        "a": ModuleSpec(name="a", depends_on=("b",)),
        "b": ModuleSpec(name="b", depends_on=("a",)),
    }

    with pytest.raises(ValueError, match="cycle"):
        module_order(specs, ["a", "b"])


def test_the_reference_module_is_discovered():
    from app.module_spec import discover_modules

    toy = discover_modules()["toy"]

    assert toy.version
    assert toy.depends_on == ("department", "position")


def test_manifest_permissions_are_declarable_and_synced():
    from app.common.security.permissions import (
        MODULE_PERMISSIONS,
        declared_custom_permission_values,
        register_module_permissions,
    )
    from app.common.security.permission import RequestPermission
    from app.common.security.sync import collect_declared_permissions

    pair = ("toy", "export")
    register_module_permissions((pair,))
    try:
        assert RequestPermission("toy:export").value == "toy:export"
        assert "toy:export" in declared_custom_permission_values()
        assert "export" in collect_declared_permissions()["toy"]
    finally:
        MODULE_PERMISSIONS.remove(pair)


async def test_seed_calls_each_module_hook_in_dependency_order(monkeypatch):
    from app import module_spec
    from app.database.seed import SeedReport, _seed_modules

    calls: list[str] = []

    async def first_hook(_session):
        calls.append("first")
        return True

    async def second_hook(_session):
        calls.append("second")
        return True

    specs = {
        "first": ModuleSpec(name="first", seed=first_hook),
        "second": ModuleSpec(name="second", depends_on=("first",), seed=second_hook),
    }
    monkeypatch.setattr(module_spec, "discover_modules", lambda: specs)
    monkeypatch.setattr(module_spec, "module_names", lambda: ["second", "first"])

    report = SeedReport()
    await _seed_modules(object(), report)

    assert calls == ["first", "second"]
    assert report.created == ["module first", "module second"]
