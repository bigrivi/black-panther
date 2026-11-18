import importlib
from pathlib import Path

# Anchored to the package, not the working directory, so the app can be started
# from anywhere (uvicorn in a container, an IDE, a different cwd).
MODULES_DIR = Path(__file__).parent / "modules"


def install_router_module():
    for module_dir in sorted(MODULES_DIR.iterdir()):
        if not module_dir.is_dir() or module_dir.name.startswith("__"):
            continue
        router_module_path = f"app.modules.{module_dir.name}.router"
        spec = importlib.util.find_spec(router_module_path)
        if spec is not None:
            importlib.import_module(router_module_path)
