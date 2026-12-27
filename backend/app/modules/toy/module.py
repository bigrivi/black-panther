"""Manifest of the reference module (P4-10).

``toy`` demonstrates the smallest useful ``module.py``: a name, a version and
the modules it builds on. Its CRUD permissions are derived from the routes, so
they are not repeated here; its frontend half lives in
``frontend/src/modules/toy/index.ts``.
"""

from app.module_spec import ModuleSpec

module = ModuleSpec(
    name="toy",
    version="1.0.0",
    # Toy models reference department and position rows.
    depends_on=("department", "position"),
)
