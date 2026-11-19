import importlib
import importlib.util

from app.module_spec import (  # noqa: F401 -- MODULES_DIR stays importable here
    MODULES_DIR,
    discover_modules,
    module_names,
    module_order,
)


def _import_if_exists(module_path: str) -> None:
    if importlib.util.find_spec(module_path) is not None:
        importlib.import_module(module_path)


def install_router_module():
    """Register every module's router and its scheduled jobs.

    ``<module>/scheduled.py`` is optional; importing it queues its jobs on
    ``scheduler_service``, which ``main.lifespan`` starts.

    A ``<module>/module.py`` manifest adds permissions (registered before any
    router, because ``RequestPermission`` validates in its constructor) and an
    ordering constraint: a module's dependencies are imported first. Modules
    without a manifest keep the alphabetical order.
    """
    from app.common.security.permissions import register_module_permissions

    names = module_names()
    specs = discover_modules()
    for spec in specs.values():
        register_module_permissions(spec.permissions)
    for name in module_order(specs, names):
        _import_if_exists(f"app.modules.{name}.router")
        _import_if_exists(f"app.modules.{name}.scheduled")
