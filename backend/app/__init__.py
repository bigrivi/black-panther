import importlib
import importlib.util
from pathlib import Path

# Anchored to the package, not the working directory, so the app can be started
# from anywhere (uvicorn in a container, an IDE, a different cwd).
MODULES_DIR = Path(__file__).parent / "modules"


def _import_if_exists(module_path: str) -> None:
    if importlib.util.find_spec(module_path) is not None:
        importlib.import_module(module_path)


def install_router_module():
    """Register every module's router and its scheduled jobs.

    ``<module>/scheduled.py`` is optional; importing it queues its jobs on
    ``scheduler_service``, which ``main.lifespan`` starts.
    """
    for module_dir in sorted(MODULES_DIR.iterdir()):
        if not module_dir.is_dir() or module_dir.name.startswith("__"):
            continue
        _import_if_exists(f"app.modules.{module_dir.name}.router")
        _import_if_exists(f"app.modules.{module_dir.name}.scheduled")
