# Module packages

A feature can be delivered as one directory on each side:

```ini
backend/app/modules/<name>/     # router, models, service, optional module.py
frontend/src/modules/<name>/    # optional index.ts(x)
```

Directories are discovered at startup, so adding or deleting one is the whole
installation step. Nothing else in the app needs editing. `toy`
(`backend/app/modules/toy/`, `frontend/src/modules/toy/`) is the reference
implementation.

## Backend

A module directory is imported from `app/__init__.py:install_router_module`:

| File             | Required | What it does                                              |
| ---------------- | -------- | --------------------------------------------------------- |
| `router.py`      | no       | Registers routes with `@register_router`                   |
| `scheduled.py`   | no       | Registers cron jobs with `@scheduler_service.scheduled_job` |
| `module.py`      | no       | Declares a `ModuleSpec` (see below)                        |
| everything else  | —        | Models, services, DTOs, plain Python                       |

A module without `module.py` behaves like before: its router and scheduled jobs
are imported in alphabetical order.

### `module.py`

```python
from app.module_spec import ModuleSpec


async def seed(session) -> None:
    """Insert this module's bootstrap rows; must be idempotent."""
    ...


module = ModuleSpec(
    name="toy",                       # must equal the directory name
    version="1.0.0",
    depends_on=("department", "position"),
    permissions=(("toy", "export"),),  # only non-CRUD permissions
    seed=seed,
)
```

- `depends_on` names other module directories (a manifest is not required on
  them). Router and scheduled-job imports run dependencies first; the rest keep
  the alphabetical order. Unknown names and cycles fail at startup.
- `permissions` lists `(resource, action)` pairs that no CRUD route derives,
  such as a custom download or export route. They become valid arguments to
  `RequestPermission` and are inserted by `sync_permissions` /
  `python -m app.cli sync-permissions`. CRUD permissions are derived from the
  routes and must **not** be repeated here.
- `seed` is awaited by `python -m app.cli seed`, dependencies first. It must be
  idempotent: it runs on every seed invocation.

### Frontend

`frontend/src/modules/<name>/index.ts` (or `.tsx` when it contains JSX)
default-exports any subset of:

```ts
import type { AppModule } from "@/modules/registry";

const module: AppModule = {
    // Replace the generated business entry, or add a page the backend index
    // does not return. Use the function form when the label is translated.
    resources: (t) => [
        {
            name: "toy",
            list: "/toy",
            create: "/toy/create",
            edit: "/toy/edit/:id",
            meta: { canDelete: true, label: t("toy.title"), parent: "business_modules" },
        },
    ],
    // Flat routes inside the authenticated layout. They render before the
    // generic `/:resource` route.
    routes: [{ path: "/toy-report", element: <ToyReport /> }],
    // Merged into i18next after the JSON bundles are loaded.
    locales: { en: { toy: { title: "Toy" } }, zh: { toy: { title: "玩具" } } },
    // New UI value types (P2-3) and per-field/column/page overrides (P2-5).
    fieldTypes: {},
    overrides: {},
};

export default module;
```

`src/modules/registry.ts` collects the directories with
`import.meta.glob`; `src/modules/register.ts` applies locales, field types and
overrides before the first render. A module resource with the same `name` as a
backend CRUD module replaces the generated entry (label, page paths, delete
flag) instead of adding a duplicate menu item. Menu visibility is still filtered
by `resource:list` permission.

## Testing

- Backend: put tests in `backend/tests/`, use the `client`, `make_user` and
  `login` fixtures for routes, and call the module's `seed` twice to prove it is
  idempotent.
- Frontend: `vitest` under `src/**/*.spec.ts`. Import `resources` from
  `@/resources` to assert the merged menu entry.
- `tests/test_module_spec.py` covers discovery, dependency order, permission
  registration and the seed hook.

## Adding a module from zero

Backend:

1. `python -m app.cli gen module note --fields "title:text,done:switch"`
   scaffolds `backend/app/modules/note/`.
2. Add `module.py` if it depends on another module or needs a custom permission
   or seed rows.
3. `python -m app.cli seed` (or restart with `SYNC_PERMISSIONS_ON_STARTUP`) to
   insert the permissions, then grant `note:*` to the roles that need it.

Frontend:

4. Create `frontend/src/modules/note/index.tsx` with `resources` and `locales`.
5. Restart the dev server; the menu entry appears for users holding
   `note:list`.

Deleting both directories restores the previous app. Rows the module created
stay in the database; drop them by hand if they are no longer wanted.

## Open question: migrations

Alembic currently has one `version_location` (`backend/migrations/versions`).
Per-module migration directories (one `version_locations` entry per
`module.py`) would let a module ship its own schema changes, at the cost of a
single ordered history across directories and a startup check that every
location exists. That is **not implemented**; every module's tables go into the
shared migration chain for now.
