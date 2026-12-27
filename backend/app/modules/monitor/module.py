"""Server/cache monitoring."""

from app.module_spec import ModuleSpec

module = ModuleSpec(
    name="monitor",
    version="1.0.0",
    permissions=(("monitor", "view"), ("monitor", "list")),
)
