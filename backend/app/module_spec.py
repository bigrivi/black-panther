"""Optional ``module.py`` manifest for pluggable modules (P4-10).

A module may declare a ``ModuleSpec`` to name itself, depend on other modules,
declare permissions no CRUD route derives, and seed its own rows. A module
without ``module.py`` keeps the previous behaviour: its router and scheduled
jobs are imported whenever those files exist.

Discovery only reads manifests; the registry in ``app/__init__.py`` decides
when routers are imported.
"""

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Anchored to the package, not the working directory, so the app can be started
# from anywhere (uvicorn in a container, an IDE, a different cwd).
MODULES_DIR = Path(__file__).parent / "modules"

#: ``async def seed(session) -> bool`` (True when it inserted rows); called by
#: ``python -m app.cli seed``.
Seed = Callable[[Any], Awaitable[bool]]


@dataclass(frozen=True)
class ModuleSpec:
    """What a module declares in ``<module>/module.py`` as ``module``."""

    name: str
    version: str = "1.0.0"
    #: Module names that must be registered (and seeded) first.
    depends_on: tuple[str, ...] = ()
    #: ``(resource, action)`` pairs used with ``RequestPermission``.
    permissions: tuple[tuple[str, str], ...] = ()
    #: Extra rows this module needs in a fresh database; must be idempotent and
    #: report whether it inserted anything.
    seed: Seed | None = None


def module_names() -> list[str]:
    """Every module directory, alphabetically."""
    return sorted(
        module_dir.name
        for module_dir in MODULES_DIR.iterdir()
        if module_dir.is_dir() and not module_dir.name.startswith("__")
    )


def discover_modules() -> dict[str, ModuleSpec]:
    """Import every ``<module>/module.py`` and return the specs by name.

    Returns:
        Module name mapped to its spec; modules without a manifest are absent.

    Raises:
        ValueError: If a manifest does not export a ``ModuleSpec`` named
            ``module`` or its spec name does not match its directory.
    """
    import importlib

    specs: dict[str, ModuleSpec] = {}
    for name in module_names():
        if not (MODULES_DIR / name / "module.py").is_file():
            continue
        manifest = importlib.import_module(f"app.modules.{name}.module")
        spec = getattr(manifest, "module", None)
        if not isinstance(spec, ModuleSpec):
            raise ValueError(
                f"app/modules/{name}/module.py must export a ModuleSpec as 'module'"
            )
        if spec.name != name:
            raise ValueError(
                f"app/modules/{name}/module.py declares name={spec.name!r}"
            )
        specs[name] = spec
    return specs


def module_order(specs: dict[str, ModuleSpec], names: list[str]) -> list[str]:
    """Order ``names`` so every declared dependency comes first.

    The input order is kept otherwise, so a module without a manifest does not
    move. Paths are depth-first, which is enough for the small dependency
    graphs a module declares.

    Args:
        specs: Manifest of every module that has one.
        names: Every module directory to register.

    Returns:
        The same names, dependencies first.

    Raises:
        ValueError: On an unknown dependency or a dependency cycle.
    """
    available = set(names)
    ordered: list[str] = []
    visiting: set[str] = set()

    def visit(name: str) -> None:
        if name in ordered:
            return
        if name in visiting:
            raise ValueError(f"module dependency cycle at {name!r}")
        visiting.add(name)
        spec = specs.get(name)
        for dependency in spec.depends_on if spec else ():
            if dependency not in available:
                raise ValueError(
                    f"module {name!r} depends on unknown module {dependency!r}"
                )
            visit(dependency)
        visiting.discard(name)
        ordered.append(name)

    for name in names:
        visit(name)
    return ordered
