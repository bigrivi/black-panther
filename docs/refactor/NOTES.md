# Refactor Notes

Working log for the refactor driven by `~/Downloads/black-panther-refactor-agent-prompt.md`.
Deviations from the document's assumptions are recorded here as required by §1.6.

## Baseline drift (repo state vs. document, recorded 2026-11-18)

The repository has moved past the reviewed baseline commit `0b3bd69` before this
refactor started. Confirmed differences (all verified by reading current code):

| Document assumption | Current reality | Impact |
|---|---|---|
| BetterCRUD 0.1.9 | better_crud 0.2.5 (0.2.6 after the FastAPI upgrade) | Verify hooks/API against 0.2.5+, not 0.1.9 |
| SQLModel 0.0.22 locked | sqlmodel 0.0.39 | P2-2 `sqlmodel._compat` situation re-checked before touching |
| FastAPI 0.111 | fastapi 0.135.1 (0.154.0 after the starlette upgrade) | — |
| Python ≥3.10 | Python 3.12, managed with `uv`, deps in `backend/pyproject.toml` (requirements.txt kept but secondary) | P0-0 dev deps go to pyproject dependency-groups + requirements-dev.txt |
| Backend error messages are zh | Backend error messages are English | Keep English (no mass translation either way) |
| `backend/.env`/`frontend/.env` tracked | Already untracked (commit `7d74776`); `backend/.env.example` exists | P0-1 partially done before start |
| `print(code)` in captcha api | Already removed | P0-2 only needs GETDEL + tests |
| `RequestPermission("role.add_user")` | `role:authorize` already used; `role.add_user` still present (2 sites) | P0-10 continues |
| fastapi-limiter unused | Replaced pre-start by a custom fixed-window limiter `app/common/security/rate_limit.py` with tests, wired to `/api/auth/login` and `/api/auth/captcha` | P0-3 considered satisfied; not reintroducing fastapi-limiter |
| A prior "WIP" working tree | Committed as baseline `2847bda` on branch `refactor/full-refactor` (contains unrelated changes: dependency upgrades, shared/value-types.json, email extension, rate limiter, .github/workflows) | Not attributable to specific doc tasks; kept intact |

## Task notes

- **P0-0**: No Docker daemon available in the working environment. `docker-compose.test.yml`
  is provided, but integration tests are also runnable directly against the local
  MariaDB (3306) / Redis (6379). conftest derives test credentials from `backend/.env`
  and uses a dedicated `<database>_test` database plus Redis db 15, so dev data is
  never touched. A local test-only DB user `bp_test` (password auth, granted only
  on `*_test` databases) was created because the local MariaDB root uses unix_socket
  auth; it is configured via `TEST_DATABASE_URL` in the untracked `backend/.env`.
- **P0-3**: implemented pre-start as a custom limiter; kept.
- **P0-8**: `data.sql` remains the seed source (until P3-1); new permission rows are
  appended as INSERTs.
- **P0-7**: `mask_operation_args` masks by key name (case-insensitive substring match on
  `password`, `token`, `secret`, `captcha`, `authorization`, `cookie`, `session`, `key`,
  `credential`, `signature`), recurses into dicts/lists with a depth cap of 10, and
  truncates serialised values at 2000 chars. `get_request_args` no longer raises on a
  malformed JSON body. Background log tasks are kept in `_running_log_tasks` so they are
  not garbage collected mid-write.
- **P0-8**: the new route-audit test (`tests/test_route_audit.py`) walks
  `route.dependant` recursively and immediately found two real gaps: enum items and
  resource actions were registered with `DependsRBAC` only (no JWT), so
  `request.auth.scopes` was empty and every call raised `TokenError`. Fixed by adding
  `DependsJwtAuth` to both CRUD dependency lists. `AllowAuthenticated` (sentinel
  `__authenticated__`) marks routes that only need a valid token. `data.sql` gained
  resource 21 (`attachment_file`) with actions 70/71 and admin grants 309/310.
- **P0-9**: `/api/schema/{module}` now requires JWT plus `{module}:list|create|edit`
  derived from the `type` query param (`ModulePermission`). Unknown modules return 404
  instead of an empty payload. `get_crud_options_index()` (`maxsize=1`) and
  `get_module_json_schema(module, type)` (`maxsize=None`) are `lru_cache`d, so tests
  assert caching through `cache_info()` rather than monkeypatching the callee — a patch
  on the module attribute is bypassed by the inner call. The frontend already degrades
  safely: `useCustom` leaves `data` undefined on error and both consumers fall back to
  an empty field list.
- **P0-10**: `app/common/security/permissions.py` is the single declaration point for
  non-CRUD permissions; `RequestPermission` raises at import time for undeclared
  strings, which surfaces typos at startup. `role.add_user` was split into
  `role:add_user` / `role:remove_user`. `reset_password` was broken (it read
  `request.user.identity` and `current_user.user_id`, neither of which exists on
  `CurrentUser`), so every call was a 500; it now uses `request.user.id`.
  `settings.PASSWORD_MIN_LENGTH` (8) applies to `UserCreate`, `reset_password` and
  `update_password`. A single-valued `Body(...)` needs `embed=True` or FastAPI rejects
  the JSON object with 422. `data.sql` gained actions 72/73 and grants 311/312.
- **P0-11**: lockout comparison now uses `settings.get_lock_duration()`; the previous
  code read `timedelta.seconds` and always added `minutes=`, so the `hour` unit was
  ignored and windows longer than a day wrapped. `LOGIN_LOCK_TIME_UNIT` is validated at
  startup. Unknown user and wrong password share `INVALID_CREDENTIALS_MSG` and the
  unknown-user path runs a dummy bcrypt verification to equalise timing. Every failure
  now records `last_error_login` (previously only the locking attempt did).
  Test note: login tests must clear the `rate_limit` Redis prefix, otherwise the
  per-IP limiter returns 429 before the lockout logic is reached.
- **P1-1**: `app/common/security/sync.py` derives permissions from the *registered*
  routes rather than from `routes.only`/`routes.exclude`: better_crud 0.2.5 attaches a
  `CrudAction` dependency carrying `(feature, action, router_name)` to every route it
  creates, so walking `route.dependant` yields exactly the routes that survived
  `only`/`exclude` plus any per-route `action` override. No conservative fallback was
  needed. The upsert is add-only (existing rows are never renamed, revived or deleted).
  `data.sql` audit (2026-11-18, dev DB, after sync):

  | Finding | Detail |
  |---|---|
  | Feature without a `resource` row | `login_log`, `operation_log` (routes exist with `only: get_many`); created by the sync |
  | `resource` row without a CRUD feature | `dashboard`, `ddd`, `policy`, `system_manager` — menu-only or stale rows, left untouched |
  | Action gaps on existing resources | `attachment_file` lacked `list`/`show`; `enum` lacked `create-item`/`edit-item`/`delete-item`/`show-item` |
  | Key/name mismatches | none: every `resource.key` equals its `feature` |

  Startup sync is controlled by `SYNC_PERMISSIONS_ON_STARTUP` (default `True`) and
  swallows failures after logging. The CLI is `python -m app.cli sync-permissions`
  (argparse, no new dependency); it imports `main` so the routers are registered first.
  Note the CLI writes to whatever `DATABASE_URL` points at — run it with the target
  environment's `.env`.
- **P1-2**: the identity cache in `jwt_authentication` is live again
  (`JWT_USER_REDIS_EXPIRE_SECONDS` defaults to 60). A cache hit still runs the
  P0-6 state check on the cached copy, so a user disabled while its key was valid
  gets 401 on the next request; the key is dropped on that rejection. Invalidation
  lives in `app/common/security/user_cache.py` and is wired through the BetterCRUD
  lifecycle hooks, not per endpoint:

  | Event | Hook | Scope |
  |---|---|---|
  | User updated / disabled / deleted | `UserService.on_after_update` / `on_after_delete` | that user (tokens revoked too) |
  | Role updated / deleted | `RoleService.on_after_update` / `on_after_delete` | every member of the role |
  | Role's action set changed | `update_role_actions` / `add_role_actions` / `delete_role_actions` | every member of the role |
  | Users added to / removed from a role | `add_user_to_role` / `remove_user_for_role` | the affected users |
  | Resource updated / deleted | `ResourceService.on_after_*` | holders of any of its actions |
  | Action updated / deleted | `ActionService.on_after_*` | holders of that action |

  The hooks open their own `SessionLocal` session: they run inside the CRUD
  service's session context but must not disturb the caller's unit of work, and
  a plain `db.session` is unavailable outside a request (which is how tests call
  them). Deleting a resource relies on the ORM cascade to remove its actions, so
  only the actions that still exist are resolved — the affected users are found
  through `role_action_link`, which is what the permission strings are built from.
  `UserService.clear_jwt_cache_user` was replaced by `clear_user_cache([ids])`;
  all call sites (auth login, token refresh, role service) were updated.
- **P1-3**: the module index is `GET /api/schema` (empty path on a router that is
  included with the `/schema` prefix; FastAPI rejects an *included* router whose path
  is empty, so the route is added on the wrapper router directly). It intersects the
  features from `collect_declared_permissions()` with the caller's `{feature}:list`
  permissions and drops `settings.SYSTEM_MODULES` — modules with a handwritten page
  plus infrastructure (`login_log`, `operation_log`, `attachment_file`) that should
  never appear as business modules. The list is built from *declared routes*, not from
  `resource` rows, so a module shows up before the sync has inserted its row; the
  `Resource.name` lookup only supplies the display label and falls back to the feature.
  On the frontend `resources(t, modules)` returns the static pages plus a
  `business_modules` group; the group is added only when the index is non-empty and
  the access-control provider lets that group through unconditionally (it has no page
  and no permission of its own). Two Refine details mattered: `can()` receives
  `params.resource` *sanitised* (children stripped), so a menu group cannot decide its
  own visibility from its children — the backend filtering is the only gate; and the
  index must be fetched once per user id, because `/user/me` runs on every route change
  and would otherwise re-fetch and rebuild `resources`, resetting menu state. `toy`'s
  hardcoded entry is gone; it now arrives through the index with `t("toy.title")`.
- **P1-4**: design only, no code. `docs/design/data-scope.md`. The document's
  assumption that one query hook covers list/detail/update/delete does not hold for
  better_crud 0.2.5: `_get()` uses `db_session.get` and bypasses `_build_query`, and
  detail, update, delete and recover all go through `_get`. So a row-level scope needs
  `_get` overridden as well, and neither `query.filters` nor `auth.filter_` can express
  a department subtree. `auth.persist` does work for stamping ownership on create
  (merged in `_create_one_entity`). Also recorded: `is_superuser` is declared but never
  read anywhere, so a superuser bypass would be new behavior; `ServiceBase.get` is the
  internal-only path (login, operation-log backfill) and must stay unscoped.

- **P0-5 / frontend build**: the pre-start dependency refresh left the frontend with
  an unbuildable combination (`@refinedev/mui@6` peers on MUI 6, root had MUI 7;
  `react-hook-form-mui` needs `@mui/x-date-pickers` <8). Aligned to the versions
  refinedev supports instead of migrating Refine to v5 (out of scope per §11):
  `@mui/material`/`@mui/icons-material` 6.4.11, `@mui/system` 6.4.11,
  `@mui/x-date-pickers` 7.29.4, `@emotion/{react,styled}` 11.13.5 (11.14 types make
  `variants` required, breaking MUI 6.4 d.ts). `npm run build` (tsc + vite) green.
  Remaining pre-existing type incompatibilities in `theme.ts`, filters and form
  elements were bridged with targeted casts; runtime behavior unchanged.


- **P2-1**: `GET /api/schema/{module}` now returns the UI schema contract v1
  (`app/modules/schema/ui_schema.py::build_ui_schema`), a flat `fields` array in
  camelCase with every key always present (`options`/`reference`/`searchKey`/`item`
  are `null` when unused, `validation` always carries all five keys) so the frontend
  never needs optional chaining. The raw pydantic schema is still reachable through
  `format=jsonschema` for the transition and `get_module_json_schema` is marked
  legacy; the frontend no longer calls it. Details that the contract had to resolve:
  nested models are **not** flattened — a `list[Model]` field gets
  `item.fields` built from the nested model (and `type` falls back to `listTable`
  when no `valueType` is declared, which is how `ToyPublic.details` renders), while
  `reference` fields stay leaves; a `seen` set stops self-referencing models at the
  second level. `readOnly` is `name == "id"` or a `primary_key` metadata entry,
  because public DTOs re-declare `id` and lose the metadata. `default` collapses
  callable factories to `null` so the payload (and its snapshot) is stable across
  requests. A `description` key was added beyond the document's sample: the form
  helper text and the list tooltip both read it. `tests/test_ui_schema.py` snapshots
  `toy` for list/create/edit (`UPDATE_SNAPSHOTS=1` rewrites them), so any shape
  change has to be an explicit snapshot edit.

- **P2-2**: `app/common/model/field.py` is now a thin wrapper around
  `sqlmodel.Field` — no `sqlmodel._compat` import, no `FieldInfo` subclass. All UI
  metadata goes through `schema_extra={"json_schema_extra": {...}}`, which sqlmodel
  0.0.39 forwards into the pydantic field, so `model_json_schema()` output is
  unchanged (the DTO snapshot proves it). The pydantic-v1-style parameters the
  document mentions (`const`, `min_items`, `regex`, …) were never declared in this
  signature; they are only reachable through `**kwargs`, so there was nothing to
  delete — the wrapper forwards exactly what it is given. `ValueType` is a
  `StrEnum` whose members are generated from `shared/value-types.json` and compared
  with it at import, and `Field(value_type=...)` coerces through the enum, so a typo
  now fails at import instead of rendering as a plain text box. Inference lives in
  `app/common/value_types.py::infer_value_type` (pure, unit-tested):
  `str→text`, `bool→switch`, `int/float/Decimal→number`, `date→date`,
  `datetime→datetime`, `Enum→select`, containers → `None`; explicit values always
  win. Two new types (`number`, `date`/`datetime`) were added to the shared list so
  inference has a target; the frontend renders them from P2-3 on, and until then a
  `number`/`datetime` column falls back to the default column and a text input.
  `readOnly` fields are now filtered out of list columns and nested tables (the
  inferred `id` would otherwise become a visible column).
  Regression net: `tests/test_model_contract.py` snapshots the MySQL `CREATE TABLE`
  DDL of every registered table (`tests/snapshots/ddl.sql`) and the
  `model_json_schema()` of every registered DTO (`tests/snapshots/dto_schemas.json`);
  both are byte-identical across this refactor. `tests/test_value_types.py` covers
  inference and the wrapper.
  Note: `app/utils/exporter.py` (and its `ExportFieldInfo`) is dead code that was
  already broken before this refactor — nothing calls it and `Field` never returned
  that class, so the exporter matched no fields. It is left untouched here because
  export is out of scope (§11); deleting it is the recommended follow-up.

- **P2-3**: field rendering is now a registry lookup. `schema-form/registry.ts` holds
  the `FieldTypeDef` map (`Form`, optional `Column`, optional `defaultValue`) and
  nothing else — it imports no components, so it stays unit-testable under vitest
  (`registry.spec.ts`; run with `--globals`, the repo has no vitest globals config).
  `field-types/` registers all 15 shared types in five files (`basic`, `choice`,
  `date`, `list-table`, `reference`), and `field-types/index.ts` spreads them into
  `registerFieldType` at import time. `fieldFactory` and `columnDefFactory` now only
  look the type up; an unregistered type renders a bordered
  `Unregistered field type: <name>` placeholder plus a `console.error` in dev, and a
  plain text input in a production build so a missing registration cannot block a
  save. `useModuleForm` imports `field-types` for its side effect before calling
  `defaultValueOf`, because the dialog can mount before any `SchemaForm`.
  Two behaviours changed on purpose: `password` now uses `PasswordElement` (it used to
  fall through to a plain text box) and its list column is a masked, unsortable,
  unfilterable `********`; `number` uses `type="number"` (react-hook-form-mui already
  converts the empty string to `null` and the rest to `Number`) with a numeric range
  filter forced to `between`, because MRT's default for a range variant is
  `betweenInclusive`, which has no CRUD operator mapping.
  `date`/`datetime` need a value the backend accepts, so `components/form/elements/date-picker`
  wraps `@mui/x-date-pickers` directly: the form value stays the string in `format`
  (dayjs is display only) and clearing writes `null`. It exists because
  `react-hook-form-mui` 7.6.0 only exports its date elements from the
  `react-hook-form-mui/date-pickers` subpath, which `moduleResolution: "Node"` cannot
  resolve; switching to `"Bundler"` was tried and works, but that is a tsconfig-wide
  change with no relation to this task. The list columns format with dayjs and filter
  with `date-range`/`datetime-range`.
  `shared/value-types.json` and `ValueType` gained `checkboxGroup`/`multiSelect`,
  which the backend enum already declared but the shared list was missing (15 types
  on both sides now); no module uses them yet, so their renderers are exercised only
  by the type checker.

- **P2-4**: field labels and page titles now go through i18next with a fallback.
  `labelOf(field, t)` in `schema-form/registry.ts` calls
  `t(field.labelKey, { defaultValue: field.label })`, so an untranslated module
  still shows the backend `title` instead of the raw key. It is used by the form
  label, the list column header, the nested list-table header and the
  `multiSelect` control label. `useModuleForm` builds the dialog title from
  `${module}.actions.add|edit` with a fallback of `<generic action> <module title>`
  (`t("actions.create")` / `t("actions.edit")` plus `t(`${module}.title`)`), so a
  module with no locale entries gets "Create Toy" rather than "toy.actions.add".
  `public/locales/{en,zh}.json` gained `toy.fields.*` entries as the worked example;
  enum option labels still come from the backend untouched (translating them is a
  separate task). Note the pre-existing `buttons.show` key holds a German string
  ("Zeigen") in `zh.json`; it is out of scope here and left as-is.

- **P2-5**: the generated `/:resource` pages are now overridable per module.
  `src/components/crud/overrides.ts` holds the registry (`registerModuleOverride`,
  `getModuleOverride`) plus the three lookups the pages use: `fieldTypeFor`
  (registered `FieldTypeDef` merged with the module's field patch), `isFieldHidden`
  and `applyColumnOverride`. `src/components/crud/index.tsx` exports thin `List` /
  `Create` / `Edit` wrappers that return the module's whole-page component when one
  is registered and otherwise render the generated page; `List` keeps rendering
  `children` (the nested create/edit outlet) next to a page override. The list page
  filters `hidden` fields and post-processes columns, and `SchemaForm` filters
  `hidden` fields and passes `schema.module` down to `fieldFactory`, which resolves
  the type through `fieldTypeFor`. A field patch without `Form` keeps the registered
  control, so `{ hidden: true }` and `{ Column }`-only patches are safe.
  Registration lives in `src/overrides/index.tsx` (imported from `src/index.tsx`
  before the first render) and currently contains a worked `toy` example: `text1`
  gets a monospace control and `text2` a bold list cell. Deleting that block restores
  the generated behaviour. The merge/lookup logic is unit-tested in
  `src/components/crud/overrides.spec.ts`; the browser behaviour was not exercised
  end-to-end (no backend running in this session).

- **P2-7**: cleanup of the example module and dead code.
  `app/modules/schema/models.py` (`FieldOptionModel` / `FieldSchemaModel`) was
  unreferenced — the UI schema is built in `ui_schema.py` from pydantic field info —
  so it is deleted. `toy` / `toy_detail` renamed `tetx1` / `tetx2` to `text1` /
  `text2` (model, `data.sql` column definitions, snapshots, locale files, the
  P2-5 override example and the README snippet). `data.sql` only names the columns
  in `CREATE TABLE`, so the `INSERT` rows stay positionally valid; an existing
  database still holds the old column names and must recreate the two tables
  (`DROP TABLE toy_detail, toy;` then re-import) before this build can query them.
  Every `Field(value_type=...)` in the application now passes a `ValueType` member,
  so a typo fails at import time; `tests/test_value_types.py` still passes plain
  strings on purpose, to keep the coercion path covered. `README.md` examples and
  the `add-value-type` skill were updated to match, and the "json schema" wording
  was corrected to the UI schema contract.

- **P2-6**: `python -m app.cli gen module <name> --fields "..."` scaffolds a dynamic
  module. Implemented without `jinja2` (not a dependency, and the templates are five
  short files): `app/scaffold.py` renders them with f-strings, so no new dependency
  was added. Field spec supports `text`/`textarea`/`switch`/`checkbox`/`number`/
  `date`/`datetime` and `reference(<module>)`; a reference also emits the
  `Relationship` and the joined `...Public` field, which the `@crud` `query.joins`
  needs to select. The generated table sets `__tablename__` explicitly, otherwise
  SQLModel derives `blogpost` from `BlogPost` and the feature/table names diverge.
  Verified by generating a `demo` module, running the route audit, the module index
  and full CRUD against it, then deleting it; `tests/test_scaffold.py` keeps the
  parsing/rendering/refusal-to-overwrite checks. Unlike the document's wording the
  templates live in Python, not `app/cli/templates/*.jinja`.

- **P3-1**: Alembic replaces the dev `create_all`. `alembic.ini` holds no URL;
  `migrations/env.py` reads `settings.DATABASE_URL` (via `make_url` +
  `render_as_string(hide_password=False)`, then `%` doubled because configparser
  interpolates). The single initial revision was autogenerated against an empty
  `photinia_db_test` and then verified two ways: `alembic check` reports no pending
  operations, and an information-schema diff (columns, types, nullability, defaults,
  indexes) between `alembic upgrade head` and `create_all` on a scratch database shows
  zero differences (the only extra table is `alembic_version`). `alembic` is the only
  new dependency (`==1.20.1`, pinned in `pyproject.toml`, `requirements.txt`, `uv.lock`).
  The dev-only `create_all` in the lifespan is gone (`app/database/init_db.py` deleted);
  tests still create their own schema in `conftest.py`.
  `python -m app.cli seed` lives in `app/database/seed.py`: it creates the user-gender
  enum + its two items, the `sys.account.register_user` parameter, the `admin` role,
  grants every declared permission (it calls `sync_permissions` first, so the rows
  exist), and the `admin` user. Every lookup is by natural key, so a second run reports
  "nothing to do" and never rewrites an existing password; the password length is
  validated against `PASSWORD_MIN_LENGTH`. `INITIAL_ADMIN_PASSWORD` is a required-at-use
  setting with no default — the CLI exits 1 with an error when it is empty. The seeded
  account has `last_pwd_modify_date = NULL`, which is the documented "first login"
  signal (the API's `is_first_login` comes from `last_login_date`, so the first login
  already reports `True`). `data.sql` is deleted; its `@photinia.com` users, admin
  password hash, business rows and department/position/toy fixtures are not carried
  over on purpose. Verified end to end on a fresh `photinia_db_test`:
  `alembic upgrade head` + `seed` + login as `admin` (200, `is_first_login=true`) and
  `GET /api/{user,role,enum}` all return 200.

- **P3-2**: Deployment. `frontend/Dockerfile` now builds the SPA and serves it from
  nginx instead of `serve` on Node, and `frontend/nginx.conf` proxies `/api` and
  `/static` to `http://api:8000`, so the browser talks to one origin and no CORS or
  `VITE_API_URL` needs configuring (`VITE_API_URL=/api` is baked in at build time).
  `backend/Dockerfile` is `python:3.12-slim` (not 3.11 — `requires-python` is 3.12 and
  the dev venv is 3.12), installs `requirements.txt` in its own layer, runs as uid 10001,
  and starts `uvicorn --host 0.0.0.0 --port 8000`. Both images copy `shared/` to
  `/shared`, which is where `app/common/value_types.py` and
  `frontend/src/constants/value-types.ts` look for the value-type list. The build
  context is the repository root for both, so `.dockerignore` lives at the root.
  `docker-compose.yml` runs mariadb/redis/api/web with healthchecks and
  `depends_on: condition: service_healthy`; `api` runs `alembic upgrade head &&
  python -m app.cli seed && uvicorn ...`, which is safe on every restart because both
  steps are idempotent. Secrets come from the new root `.env.example`. Ports are now
  consistent at 8000 (was 8081 in `app/scripts.py`, `backend/README.md` and
  `frontend/.env.example` while `main.py` already used 8000). Two latent cwd bugs were
  fixed on the way: `app/__init__.py:install_router_module` read `"app/modules"` and
  `main.py` mounted `StaticFiles(directory="static")` — both only worked when the
  process started in `backend/`, which a container does not guarantee.
  **Not verified end to end**: this machine has no Docker daemon
  (`/var/run/docker.sock` missing), so `docker compose up` was never run. What was
  checked instead: the compose file parses and every service/healthcheck/depends_on is
  as intended, `frontend/nginx.conf` passes `nginx -t`, `npm ci` resolves against
  `package-lock.json`, `npm run build` succeeds with `VITE_API_URL=/api` (the bundle
  contains `/api` and no `localhost:8000`), and the app imports with a foreign cwd.

- **P3-4**: Frontend tests and cleanup. Vitest runs through `vite.config.ts` (added a
  `test` block: `globals: true`, `environment: "jsdom"`), so the two pre-existing
  specs that used bare `describe` now run; `npm test` is `vitest run`. New
  `src/libs/axios.spec.ts` covers the P0-5 interceptor with a stubbed axios adapter:
  two concurrent 401s share one `/auth/token/new` call (verified by temporarily
  breaking the single-flight guard: the test then fails with "called 2 times"), and
  a 403 surfaces as an `HttpError` without touching the stored tokens. The P2-3
  registry test (`registry.spec.ts`) already covered register/lookup/unknown type.
  `yarn.lock` is gone (npm is the only package manager) and the package is renamed
  `black-panther-frontend` in `package.json` and `package-lock.json`.
  **Register/ForgotPassword: option A** — the routes, the two page files and the
  "Forgot password?" link on the login page are removed, because the backend has no
  endpoint for either. Their unused i18n keys are left in place. The dashboard is now
  a placeholder card (name, roles, last login) instead of returning `null`; that
  needs `last_login_date` on `CurrentUser`, so `app/modules/user/models.py` exposes it
  (additive; it is not part of the CRUD DTO snapshots because `user` is a handwritten
  module) and `tests/test_auth_flow.py` asserts `/api/user/me` returns it after login.
  The three tracked `.DS_Store` files were untracked (`git rm --cached`); the root
  `.gitignore` already ignored `.DS_Store`, and the files stay on disk so Finder does
  not have to recreate them.

- **P3-3**: CI. `.github/workflows/test.yml` (the old two-step job) became
  `ci.yml` with three jobs: **backend** (Python 3.12, mariadb 10.11 + redis 7
  services, `pip install -r requirements*.txt`, `ruff check .`, `ruff format
  --check .`, `pytest -q`), **frontend** (Node 20, `npm ci`, `tsc --noEmit`,
  `npm run lint`, `npm test`, `npm run build`) and **docker** (builds both images,
  no push). Two documented deviations:
  - Python **3.12**, not 3.11: `requires-python = ">=3.12"` in `pyproject.toml`
    and the dev venv are 3.12, so 3.11 would not install.
  - No new `ruff.toml`: `pyproject.toml` already carries a rule set
    (`E4,E7,E9,F` + the formatter) that passes on the current tree, and a
    `ruff.toml` would *override* it with the weaker `E9,F63,F7,F82` baseline.
    The intent (a ruff gate that is green today) is met, and the rules can be
    widened in place later.
  A `..._test` database is created by `tests/conftest.py`, so the service runs as
  root (`MARIADB_ROOT_HOST=%`) instead of the restricted `MARIADB_USER`.
  `ruff>=0.8` was added to `requirements-dev.txt` so the CI install matches
  `uv run check`, and `frontend/package.json` gained `"lint":
  "eslint src --ext .ts,.tsx"`. That surfaced two real problems in
  `.eslintrc.json`: it had no `@typescript-eslint/parser`, so eslint could not
  parse a single `.ts` file, and once the parser was in, 112 files failed
  `simple-import-sort/imports`. Both were fixed (`--fix` reorders import blocks
  only; `tsc`, `vitest` and `npm run build` still pass). `.pre-commit-config.yaml`
  adds ruff (+format) for `backend/`, the eslint script for `frontend/src`, plus
  `end-of-file-fixer`, `check-added-large-files`, `check-merge-conflict` and a
  hook that refuses `.env*` files (`.env.example` excluded). README now shows the
  CI and MIT badges.

- **P3-5**: Request-scoped transactions — **inventory only, no behaviour change**,
  using the §P3-5.5 escape hatch. `docs/refactor/transactions.md` lists every
  `commit()`/`flush()` call site with its business flow. Findings: (a) BetterCRUD
  commits inside `crud_create_one`/`crud_update_one`/`_batch_delete`/
  `_soft_delete`/`crud_recover_one` and exposes no switch to disable it, so a
  middleware-level commit/rollback would be decorative for every CRUD route; (b)
  the scheduler cleanup, the login/operation-log writers, the startup permission
  sync and the CLI seed all write outside a request, so removing the commits from
  `ServiceBase` would silently lose those writes (the attachment cleanup would
  delete files without marking the rows); (c) `crud_update_one` commits *before*
  `on_after_update`, so `DepartmentService`'s tree update is already a second
  transaction. `update_role_actions` turned out to be atomic already (validate
  everything, then one commit), so instead of a change it got a regression test
  (`tests/test_transactions.py`) — verified to fail when a commit is inserted
  into its validation loop. The doc ends with the concrete plan for a follow-up
  PR (override the five BetterCRUD write methods, keep explicit commits for the
  non-request writers, share the request session with the log writers).

- **P3-6**: Dependency audit + JWT library swap. `docs/refactor/dependency-audit.md`
  records `pip-audit` (28 advisories in 4 packages after the swap) and `npm audit`
  (44 advisories: 5 critical / 28 high / 8 moderate / 3 low), split into
  "directly fixable" (python-multipart, aiomysql, python-dotenv, react-router,
  vitest/vite) and "needs a human call" (starlette 0.52 → 1.x, because FastAPI
  0.135 has no 1.x-tested release and no 0.x starlette fixes the advisory;
  @refinedev/simple-rest, which pins query-string 7). **No dependency was
  upgraded** — the task forbids batch upgrades and each bump needs its own
  commit. The audit also reports unused dependencies without deleting them
  (`aiohttp`, `sqlalchemy_utils`; `pandas`/`xlsxwriter` only via the unimported
  `app/utils/exporter.py`; `pillow` only via the unimported
  `app/utils/thumbnail.py`) and two undeclared frontend imports (`axios`,
  `dayjs`), which work only because a transitive dependency hoists them.
  `python-jose==3.3.0` was replaced by `pyjwt==2.15.1` (greenlet/`uv` removed
  `python-jose`, `ecdsa`, `rsa`, `six` from the lock). `jwt_decode` keeps the
  same contract: `ExpiredSignatureError` → "Token expired"; everything else
  (`InvalidTokenError`, a missing/non-numeric `sub` → `KeyError`/`TypeError`/
  `ValueError`) → "Invalid token". `tests/test_jwt.py` pins all four cases and
  the P0-4 refresh/flow tests still pass.

- **P4-9**: PostgreSQL support. The dialect coupling is gone from application
  code: `sqlalchemy.dialects.mysql` now appears only in
  `app/common/model/types.py`, which owns the two MySQL-specific spellings
  (`TINYINT` for the `IntEnumType` column, and the `ON UPDATE` /
  `DEFAULT 1` server defaults). Both are compiled per dialect through
  `with_variant` / `@compiles`, so **one** model definition and **one** Alembic
  revision serve both backends, and the MySQL `CREATE TABLE` snapshot is
  byte-identical to the one before this task (`tests/snapshots/ddl.sql`
  unchanged). A second snapshot (`ddl_postgres.sql`) is rendered from the same
  metadata, so a type that only exists on one dialect fails the test.

  Dialect differences that were checked and how they ended up:
  - **Case-insensitive filters**: `mapOperator` maps Refine's `contains` to
    `$contL` and `containss` to `$cont`. `$contL` is `ilike`, which is
    case-insensitive on both backends; `$cont` is `LIKE`, which is
    case-insensitive on MariaDB's default collation and case-*sensitive* on
    PostgreSQL. `$cont` is only reachable from an explicit
    `containss` filter, so the default search behaviour is already portable and
    nothing was changed.
  - **`$length`** uses `func.length`, which does not exist on PostgreSQL
    (`length()` does). Not reachable from the frontend and unused by the
    application, so it is left alone (it would need a BetterCRUD patch).
  - **Reserved words**: `user`, `enum`, `role`, `resource`, `action` are table
    names. SQLAlchemy quotes identifiers per dialect, and the PostgreSQL snapshot
    shows `"user"` quoted everywhere it is referenced; no rename was needed.
  - **Autoincrement**: `BIGINT` primary keys become `BIGSERIAL` on PostgreSQL and
    keep `AUTO_INCREMENT` on MySQL, both from the same `Field(sa_type=BIGINT)`.
  - **JSON**: `Column(JSON)` maps to `JSON` on both backends; no JSON operators
    are used in SQL.
  - **`GROUP BY`**: no raw `GROUP BY` exists in application code.
  - **Naive timestamps**: `timezone=True` was dropped from every timestamp
    column. The application only ever writes `datetime.now()` (naive wall clock),
    so MariaDB returned naive values while PostgreSQL returned aware ones, and
    `datetime.now() - user.last_error_login` raised `TypeError` on PostgreSQL
    (the login-lock test caught it). Declaring the columns naive makes both
    backends return what was stored. The MySQL DDL is unchanged by this
    (`DATETIME` was already timezone-less).

  `asyncpg` is installed through `backend/requirements-postgres.txt` and the dev
  dependency group, so `uv sync` covers both and a pip install on MySQL is
  unaffected. `docker-compose.yml` gained a `postgres` service behind the
  `postgres` profile (MariaDB still starts, which is harmless), `.env.example`
  documents both `DATABASE_URL` forms, and CI runs the whole backend suite twice
  through a `db: [mysql, postgres]` matrix.

  Verified: `pytest` 123 passed on MariaDB and 123 passed on PostgreSQL;
  `alembic upgrade head`, `alembic check` ("no new upgrade operations") and
  `python -m app.cli seed` (idempotent on a second run) on a fresh PostgreSQL
  database; MySQL DDL snapshot diff against the previous commit is empty.
  `docker compose config` could not be run (no Docker daemon on this machine),
  so the compose change is validated by YAML parsing only.

- **P4-1**: log pages. Backend: `login_time` / `operation_time` / `status` /
  `user_id` on both log tables are now indexed (migration `dbf02553e950`), and
  both CRUD controllers pass `query={"sort": [...DESC]}` so a plain `GET` is
  newest-first. `settings.LOG_RETENTION_DAYS` (default 90) feeds
  `app/modules/operation_log/scheduled.py::purge_expired_logs`, a hard `DELETE`
  registered as a 03:00 cron job; it takes an injectable `now` and is idempotent.
  Frontend: `src/pages/logs/` holds two read-only lists (no create/edit/delete
  buttons), the operation log opens a detail drawer with the masked `args` as
  formatted JSON.

  - **Scheduled jobs were never registered.** `install_router_module` imported
    only `app.modules.*.router`, so `attachment_file/scheduled.py` (the
    pre-existing attachment cleanup job) had never been imported and its cron
    entry was never queued — `scheduler_service.registered_jobs` was empty at
    startup. `app/__init__.py` now also imports `app.modules.*.scheduled` when
    the file exists. This is a behaviour change for the attachment cleanup job:
    it starts running for the first time.
  - **Default sort location**: `prepare_order` produces an empty `order_by()`
    when no `sorts` arrive, so the default had to live in the CRUD options
    (`query={"sort": ...}`), not in the model. `GetQuerySorts` prefers the
    request's `sort` parameter, so a client-side sort still wins.
  - **Indexes are not in the DDL snapshot**: `tests/snapshots/ddl.sql` is
    rendered with `CreateTable` only, so `create_index` statements never appear
    there and the snapshot is unchanged by this task.
  - **Frontend filters**: the log pages reuse `useTable`, so filters go through
    the existing `s` payload (`$between` for the datetime range, `$eq` for
    status). `tests/test_log_pages.py` pins that exact payload shape because the
    pages are the first callers of a datetime-range filter on a non-`created_at`
    column.

- **P4-2**: self-service profile. `User` gained `phone` and `avatar_id`
  (migration `a3c9f1d2b7e4`, down_revision `b7d1e4c8a2f6`). `GET`/`PUT
  `/api/user/profile` are guarded by `AllowAuthenticated` and write only
  `PROFILE_EDITABLE_FIELDS` (`user_name`, `email`, `phone`, `gender_id`,
  `avatar_id`); `UserProfileUpdate` is a separate whitelist model, so
  `is_superuser`, `is_active`, `roles`, `positions`, `department_id` and
  `valid_state` are dropped by pydantic before the service sees them.
  `GET /api/user/me/login_logs` pages the caller's own rows through
  `LoginLogService.get_paginated_list` + `pagination_ctx(PageAlways)`.
  `GET /api/user/me/avatar` streams the caller's avatar. Frontend `/profile`
  has three tabs (basic info / password / login history), reached from the
  header user menu, which also renders the avatar.

  - **The `user` ↔ `attachment_file` foreign key cycle**: `avatar_id` is
    declared `use_alter=True`, so `sorted_tables` still orders the tables and
    `create_all` keeps working; the constraint is created explicitly in the
    migration. The DDL snapshots do not contain it (they render `CreateTable`
    only), which is why `ddl.sql` / `ddl_postgres.sql` only gained the two
    columns. Test teardown therefore has to break the reference by hand before
    the reverse-order `DELETE` loop — `conftest._clean_tables` now nulls
    `user.avatar_id` first.
  - **Avatar read path bypasses `attachment_file:download`** on purpose: the
    header renders the avatar for every signed-in user, and a regular account
    has no attachment permissions. `GET /api/user/me/avatar` reads
    `request.user.avatar_id` itself, so it can only ever return the caller's own
    file. `FileResponse` is used rather than `StreamingResponse` because the file
    lives outside `/static` (`ATTACHMENT_FILE_STORE` base path) and `FileResponse`
    handles range requests and `Content-Length` for free. A missing row is a 404
    `No avatar`; a row whose file disappeared from disk is a 404
    `Avatar file is missing`, so a stale reference degrades to the initial-letter
    fallback instead of a 500.
  - **Avatar ownership check**: `_claim_avatar` requires
    `author_id == caller`, a `mime_type` starting with `image/`, and marks
    `is_used` so the attachment cleanup job will not delete it. Upload itself
    still goes through `POST /attachment_file/upload`, which needs
    `attachment_file:upload`; the profile page hides the upload button when
    `useCan({resource: "attachment_file", action: "upload"})` is false.
  - **Identity cache**: `update_profile` calls `clear_user_cache`, because
    `phone` and `avatar_id` are part of `CurrentUser` and would otherwise stay
    stale for the cache TTL.
  - **Frontend data access**: the profile page uses `useCustom` /
    `useCustomMutation` rather than the data provider's `getList`, because
    `user/profile` and `user/me/login_logs` are not CRUD resources. The avatar
    hook is the one place that calls `axiosInstance` directly — it needs
    `responseType: "blob"`, which the data provider cannot express. The blob is
    turned into an object URL and broadcast through a module-level listener set
    (`refreshAvatars()`) so the header and the profile tab update together.
  - **`profile` is a hidden resource**: `src/resources.tsx` registers it with
    `meta.hide: true` so `useResource`/`useMenu` can resolve the `/profile`
    route without adding a sidebar item.
  - **`login-log-columns.tsx`** was extracted from `login-log-list.tsx` so the
    admin page and the profile tab share one column definition. The file must
    stay `.tsx` (it renders `DateField`); a `.ts` extension fails the build.
  - **Optional controls degrade instead of 403ing**: `EnumSelectElement` fetches
    `enum:list`, which a regular account does not have, so the gender select and
    the avatar upload button are wrapped in `useCan` and simply disappear.
  - The "online sessions" tab is still missing — it belongs to P4-3.

  Verified: `pytest` 135 passed on MariaDB and 135 passed on PostgreSQL,
  `uv run check` clean; `alembic upgrade head` + `alembic check` on a fresh
  database for both backends; `npx tsc --noEmit`, `npm run lint`,
  `npm test` (18 passed) and `npm run build` all pass.

- **P4-8**: field-level change history. New table `sys_audit_log` (migration
  `c4f7a1e93b58`, down_revision `a3c9f1d2b7e4`) with `trace_id`, `entity`,
  `entity_id`, `action`, `actor_id`, `actor_name`, `actor_type`, `changes`
  (JSON `[{field, old, new}]`) and `created_at`; indexes on `(entity,
  entity_id)` and `created_at`. The list endpoint is read-only
  (`routes={"only": ["get_many"]}`) and guarded by `audit_log:list`, which
  `collect_declared_permissions()` derives from the CRUD dependency like any
  other module.
  - **Collection is session-event based, with one documented deviation.**
    `app/modules/audit_log/collector.py` listens on the synchronous
    `sqlalchemy.orm.Session` (`before_flush` builds the rows,
    `after_flush` writes them), so it sees the generated CRUD routes *and* the
    handwritten services, the seed and the CLI — all of which write through the
    session. `event.listen` on the async `sessionmaker` raises
    `InvalidRequestError`, hence the sync class.
  - **Why the flush is split in two**: a `before_flush` hook cannot know the
    primary key of a row it is about to insert. The intent is captured in
    `before_flush` (`session.info["audit_pending"]`) and the audit rows are
    inserted in `after_flush`, where `entity_id` is populated. A re-entrancy flag
    (`session.info["audit_writing"]`) stops the audit insert from being audited
    itself.
  - **Deletes bypass the unit of work — the one deviation from the document.**
    BetterCRUD deletes with a Core `DELETE` (`_batch_delete`) or a Core `UPDATE`
    of `expiry_at` (`_soft_delete`), so `session.deleted` stays empty and no
    session event fires. Deletions are therefore recorded from
    `ServiceBase.on_before_delete`, which BetterCRUD calls immediately before
    the statement, in the same transaction. The `session.deleted` branch is kept
    because plain ORM deletes (the seed, tests) still hit it.
  - **Rollback safety**: audit rows go through the same session, so a rolled
    back business write takes its audit row with it
    (`test_rollback_discards_the_audit_row`). Each insert runs inside its own
    `begin_nested()` savepoint and swallows the error, so a broken audit table
    degrades to a log line instead of failing the user's request
    (`test_failed_audit_write_does_not_fail_the_request`).
  - **Opt-out**: `BaseMixin` gained `__audit_exclude__` (whole model) and
    `__audit_exclude_fields__` (columns). The collector also skips every `sys_*`
    table and every `*_link` association table, and always skips `created_at`,
    `updated_at` and `expiry_at` — otherwise a soft delete would produce two
    entries for one click and every write would log a timestamp change.
  - **Masking** reuses `settings.OPERA_LOG_MASK_KEYS` (P0-7) and stores `"***"`
    for both `old` and `new`, so a changed password is visible as a change but
    never as a value. Free-form values are truncated at 2000 characters and
    non-JSON types (datetime, Decimal, Enum, bytes) are stringified.
  - **`actor_name` is a snapshot**, not a join: users get renamed and soft
    deleted, and the trail must stay readable. `actor_type` defaults to `human`
    and falls back to `system` when there is no request (seed, CLI).
  - **Frontend**: the audit list is a hand-written page like the other two log
    pages (`/audit-logs`, system menu). The per-record history is
    `ChangeHistoryButton` in `src/components/change-history`, inserted into the
    dynamic module dialog and the seven hand-written drawer forms, rendered only
    for `action === "edit"` and only when
    `useCan({resource: "audit_log", action: "list"})` allows it. Field names are
    translated through the namespace of the owning module
    (`FIELD_NAMESPACES` + camelCase), falling back to `entity.field`.
  - **Also fixed here (found by running the suite on PostgreSQL)**: path ids
    arrive as text, and BetterCRUD handed `'1'` to `Session.get` and to
    `id IN (...)`. MySQL coerces it, asyncpg raises
    `'str' object cannot be interpreted as an integer`, so detail, update and
    delete all failed on PostgreSQL. `ServiceBase.coerce_primary_key` converts
    the value to the primary key's Python type (returning `None`, i.e. "not
    found", when it cannot), and is applied in `get`, `_get` (the hook behind
    get/update/delete) and `crud_delete_many`. `tests/test_crud_id_coercion.py`
    pins the behaviour on both dialects.

  Verified: `pytest` 146 passed on MariaDB and 146 passed on PostgreSQL;
  `alembic upgrade head` + `alembic check` with no pending operations on
  `photinia_db_test` (MySQL) and `p49_mig` (PostgreSQL); `uv run check` clean;
  `npx tsc --noEmit`, `npm run lint`, `npm test` (18 passed), `npm run build`
  and `prettier --check` on the new files all pass. Browser-level e2e of the
  history drawer was not run — no browser harness in this repo.

- **P4-3**: sessions per device, plus the online-user page. A login now mints a
  `sid` (`uuid4().hex`) that travels in the `sid` claim of both the access and
  the refresh token; `create_new_token` takes it as a parameter, so a refresh
  keeps the device on the same session. `app/common/security/session.py` owns
  the Redis layout:

  | Key | Type | Contents |
  |---|---|---|
  | `session:{user_id}:{sid}` | hash | identity snapshot, ip, user agent, os, browser, device, `login_time`, `last_seen` |
  | `session_owner:{sid}` | string | owning user id, so an admin can kick by `sid` alone |
  | `session_index:{user_id}` | zset | the user's sids, scored by `last_seen` |
  | `session_index` | zset | `{user_id}:{sid}` for every session, scored by `last_seen` |

  All four share the `session` prefix so one `delete_prefix` (test cleanup,
  `revoke_all_tokens`) clears them. TTLs follow
  `TOKEN_REFRESH_EXPIRE_SECONDS`, i.e. a session cannot outlive the refresh
  token that anchors it.
  - **`jwt_decode_claims` split out of `jwt_decode`**: authentication needs the
    `sid` as well as the subject. `jwt_decode` keeps returning `int` so the
    existing callers (`get_current_user`, the refresh path) are untouched.
  - **`jwt_authentication` checks the session, then touches it**: a deleted
    session means 401 even though the token key in Redis has not expired yet,
    which is what makes a kick immediate. `last_seen` is written at most once
    per `SESSION_TOUCH_SECONDS` (60) so a busy client does not write Redis on
    every request; the throttle is a read of the hash, not a separate key.
  - **`revoke_all_tokens` deletes the sessions first** and then clears the
    token keys by prefix. Either half alone is enough to lock a user out, but
    both are needed to leave no live session for the online-user page to show.
  - **The two self-service routes live in `auth`**, not in `user`:
    `GET /api/auth/sessions` returns a **flat array** (the data provider accepts
    an array as a list response, so the profile tab needs no page wrapper), and
    `DELETE /api/auth/sessions/{sid}` answers 404 for a sid that is not the
    caller's own — an outsider cannot tell "someone else's" from "gone".
  - **`online_user` is a module without `models.py`**: it only lists and revokes
    sessions, so it registers `GET /api/online_user` and
    `DELETE /api/online_user/{sid}` behind `online_user:list` /
    `online_user:kick` (both added to `CUSTOM_PERMISSIONS`, and the feature to
    `SYSTEM_MODULES` so it never shows up as a business module). Its paths are
    `""` and `"/{sid}"` because `register_router` already prefixes them.
  - **`SessionPublic` / `SessionPage` live in `app/modules/auth/models.py`**:
    `import main` registers every `models.py` table, so giving `online_user` its
    own `models.py` with no table in it would just add an import cycle for a
    schema the auth module already owns.
  - **Frontend**: the profile gained a fourth tab (在线会话) and the system menu
    gained 在线用户. Both pages share `src/pages/online-users/session-columns.tsx`
    (`sessionColumns(t, {showUser, onKick})`, with the current session shown as
    a chip instead of a kick button) and the `useKickSession(resource, url)`
    hook, which confirms, deletes and invalidates the list. `url` must be a
    module-level function: an inline arrow would make the memoized column
    definitions change on every render.

  Verified: `pytest` 154 passed on MariaDB and 154 passed on PostgreSQL (the
  8 new cases in `tests/test_sessions.py` cover two logins = two sessions, a
  kick that 401s one device and leaves the other alive, refresh keeping the
  session, a user unable to kick someone else's session, password change
  dropping every session, logout ending only its own, the admin list + kick, and
  the 403s without the permissions); `uv run check` clean; `npx tsc --noEmit`,
  `npm run lint`, `npm test` (18 passed), `npm run build` and
  `prettier --check` on the new files all pass. No browser-level e2e — the repo
  has no browser harness.

- **Dependency upgrade: FastAPI 0.135.1 → 0.154.0, starlette 0.52.1 → 1.10.0**
  (user-approved exception to the "no dependency upgrades" rule; the starlette
  0.x line has no fixed release for PYSEC-2026-161/248/249/2280/2281).
  - **Versions**: fastapi 0.154.0, starlette 1.10.0, fastapi-pagination 0.15.16,
    better_crud 0.2.6, plus opentelemetry-api 1.45.2 (new hard dependency of
    fastapi). `pydantic` resolves to 2.14.3, still inside the declared
    `>=2.12.5,<3`.
  - **Why not fastapi 0.165.0 (the newest)**: from 0.155.0 FastAPI removed the
    `**extra` passthrough of `Query()`, so `better_crud/pagination.py`'s
    `Query(default=None, gte=0)` raises `TypeError` at import. better_crud
    0.2.6 is the latest release and its `main` branch still uses `gte`, so the
    fix is upstream-only. 0.154.0 (2026-10-20) is the last release that accepts
    the legacy spelling and it already accepts starlette 1.x
    (`starlette>=0.46.0`), so it is the newest version that works without
    vendoring or patching a third-party package.
  - **Why not fastapi-pagination 0.16.x**: 0.16 requires `pydantic>=2.13.4` and
    drops the `paginate()` sync overload our `ServiceBase.get_paginated_list`
    used. 0.15.16 is the last release with the `paginate` overload; the call was
    switched to `await apaginate(...)` (the documented replacement) so the
    deprecation warning is gone. `<0.16` is pinned for the same reason.
  - **`iter_route_contexts`**: FastAPI 0.137.0 stopped cloning child routes into
    `router.routes` on `include_router`; it stores an `_IncludedRouter` object
    instead. `collect_declared_permissions()` (`app/common/security/sync.py`)
    and `tests/test_route_audit.py` therefore walk
    `fastapi.routing.iter_route_contexts(...)`, which flattens the nesting and
    still exposes `path`, `methods` and `dependant`. Without it, permission
    sync saw zero actions for `enum` and `resource` (their sub-router is
    included) and the route audit saw zero `/api` routes.
  - **Starlette 1.x removals**: `on_startup`/`on_shutdown`/`add_event_handler`
    and `@app.middleware` are gone from `Starlette`, but FastAPI keeps its own
    copies and re-registers them, and this project only uses `lifespan`, so
    nothing changed. `root_path` is deprecated in 0.146.0 and unused here.
  - **Behaviour checked but unchanged**: form `bool` defaults (0.162.0), JSON
    `null` vs. omitted (0.151.0), native OpenTelemetry (0.143.0 — opt-in, and
    `app._native_telemetry.enabled()` is `False` for a bare `FastAPI()`).
  - **Leftover warnings, accepted**: `fastapi/testclient.py` emits
    `StarletteDeprecationWarning: Using httpx with starlette.testclient is
    deprecated; install httpx2 instead` on import (tests only, two smoke
    tests); `main.py:39` still trips `DeprecationWarning: Call to deprecated
    close` from the redis client, which predates this change.

  Verified: `uv run pytest` 154 passed on MariaDB and 154 passed on PostgreSQL;
  `uv run check` clean; `uv run python -c "import main"` clean under
  `-W error::DeprecationWarning`; `app.openapi()` still renders 67 paths;
  `uv run dev` boots and serves (`/api/schema/modules` answers 401 without a
  token, i.e. the routes and the JWT dependency are wired);
  `uv pip install --dry-run -r requirements.txt` resolves to the same versions
  as `uv.lock`, so the Dockerfile's `pip install -r requirements.txt` stays
  consistent. `pip-audit` afterwards: 18 advisories left in aiomysql,
  python-multipart and python-dotenv, none in starlette/fastapi. Frontend
  untouched (no rebuild needed).

- **P4-4**: storage abstraction, upload hardening and the file admin page.
  - **`StorageBackend`** (`save` / `open` / `delete` / `exists`) lives in
    `app/extensions/file_storage.py` with `LocalStorage` and `S3Storage`;
    `get_storage()` caches one instance per process and `reset_storage()` drops
    it (tests). Selecting `STORAGE_BACKEND=s3` without boto3 or `S3_BUCKET`
    raises a `RuntimeError` at first use, i.e. at startup. boto3 is isolated in
    `backend/requirements-s3.txt` — not in `pyproject.toml`, so a plain
    `pip install -r requirements.txt` stays unchanged.
  - **Keys are server-generated**: `YYYYMMDD/<uuid4hex>.<ext>`, so a client
    filename never reaches a path. `LocalStorage._resolve` rejects anything that
    would leave `ATTACHMENT_FILE_FOLDER` (`StorageError`), and uploads from
    `../../evil.txt` land under the root with the name `evil.txt`.
  - **`AttachmentFile.path` now holds that logical key. No migration**: the
    column is still a string and `LocalStorage` also resolves a legacy absolute
    path when it points inside the storage root, so existing rows keep working
    (`test_local_backend_still_reads_absolute_paths_inside_the_root`). A legacy
    absolute path outside the root is treated as missing, which is the same
    outcome as the old code's 404.
  - **Upload**: extension + MIME whitelist from
    `ATTACHMENT_ALLOWED_EXTENSIONS` / `ATTACHMENT_ALLOWED_MIME_TYPES` (both must
    match), empty files rejected, and the body is read as `limit + 1` bytes so
    an oversized upload is refused without buffering the whole file.
  - **Download**: only `application/pdf` and
    `image/{bmp,gif,jpeg,png,webp}` are served `inline`; everything else —
    notably `text/html` and `image/svg+xml` — is forced to `attachment`, always
    with `X-Content-Type-Options: nosniff`. The filename is RFC 5987 encoded and
    CR/LF are stripped (`content_disposition`).
  - **CRUD**: `routes={"only": ["get_many", "get_one", "delete_many"]}`; the
    grouped route covers single deletes too (`DELETE /api/attachment_file/{id}`)
    and the `delete` permission is derived by the existing `ACTION_MAP`.
    `on_after_delete` removes the stored object (a failing backend is logged,
    never blocks the row delete). Note the row itself is still soft-deleted
    (`expiry_at`) while the bytes are really gone.
  - **`AttachmentFile.author` needs
    `foreign_keys="[AttachmentFile.author_id]"`**: `user.avatar_id` (added by
    P4-2) points at the same table, so the bare relationship raised
    `AmbiguousForeignKeysError` on every list query.
  - **Frontend**: 系统 → 文件管理 (`/attachments`); columns are name, size,
    type (extension + MIME), uploader, status (`is_used`) and upload time;
    filters cover name, extension, uploader (`author.login_name`, a nested field
    better_crud resolves) and `is_used`. Preview and download go through
    `src/hooks/useAttachmentFile` (blob + object URL) because the download
    endpoint needs the bearer token, same reason as `useAvatarUrl`. Delete
    reuses the shared `DeleteButton` with an explicit `resource`, and both
    actions are hidden without `attachment_file:download`.
  - **Verified**: `tests/test_attachment_storage.py` (28 cases) runs each
    backend-dependent test twice — `local` and `s3` backed by `moto`; a real
    MinIO was not available on this machine. Total 182 passed on MariaDB and
    182 passed on PostgreSQL; `uv run check` clean; `npx tsc --noEmit`,
    `npm run lint`, `npm test` (21 passed) and `npm run build` pass. No
    browser-level check of the new page.
  - **Leftover**: `filestorage` and `aiofiles` are no longer imported by `app/`
    or `tests/` but are still in `pyproject.toml`; `app/utils/thumbnail.py` and
    `app/utils/fs.py` have no remaining callers. Removing them is a dependency
    decision that belongs with the other unused-package question.

- **P4-5**: multi-instance safe scheduling plus the job admin page.
  - **Lock**: every fire takes `SET scheduler_lock:{job_id}:{slot} NX EX
    settings.SCHEDULER_LOCK_TTL_SECONDS` (default 300). The slot is the fire
    time APScheduler announces through `EVENT_JOB_SUBMITTED`, formatted in UTC,
    so every instance computes the same key for the same fire. The key is never
    released explicitly: it is used by exactly one slot, and a short-lived
    delete could remove another instance's key after a TTL expiry.
  - **Calls outside the scheduler** (tests, a direct `execute`) fall back to the
    current minute as the slot, which two instances still compute identically.
  - **Registry**: `scheduled_job` now also keeps `trigger_args` — the five
    crontab fields for `cron`, the decorator kwargs for anything else — and
    returns the function unchanged (it used to return `None`, i.e. every
    decorated module attribute was `None`). `second` must be `0`/`00`; a
    sub-minute cron is refused at import because a crontab cannot express it,
    and no registered job needs it. `registered_jobs` / `start_tasks` became
    instance attributes so two service instances (the acceptance scenario) do
    not share a registry.
  - **Sync is add-only**: at startup missing rows are inserted with the
    decorator defaults; existing rows keep `enabled` / `trigger_args`, so an
    administrator's edit survives any number of restarts. A job removed from
    code keeps its row and its history but is never scheduled and cannot be
    reached through the API (`_registered` answers 404).
  - **Recording**: the wrapper writes `sys_job_log` (`job_id`, `started_at`,
    `ended_at`, `status`, `error`, `trace_id` from the correlation id) and
    mirrors `last_run_at` / `last_status` on `sys_job`. An exception is caught,
    logged and truncated to the 255-char `error` column, so one failing job
    cannot stop the scheduler; a failure while recording is logged, never
    raised.
  - **API**: `GET /api/job`, `PUT /api/job/{job_id}` (`enabled` and/or
    `crontab`), `POST /api/job/{job_id}/run`, `GET /api/job_log?job_id=&limit=`.
    A bad crontab is rejected by a pydantic `field_validator` with 422 before
    anything is stored, and `POST /run` runs the registered callable — a client
    can never supply a function, command or script. Permissions `job:list`,
    `job:update`, `job:run`, `job_log:list` are in `CUSTOM_PERMISSIONS`; both
    features are in `SYSTEM_MODULES` so they never show up as business modules.
  - **`main.lifespan` now opens Redis before starting the scheduler**, so a job
    firing in that window still finds its lock store (it used to be the other
    way round).
  - **Frontend**: 系统 → 定时任务 (`/jobs`) lists job id, crontab, enable
    switch, last run and last result; the cron dialog saves through the API
    (server-side validation is the source of truth), "立即执行" posts and shows
    the returned status, and the log drawer loads the last 50 runs with
    `useCustom`. Each control is hidden without `job:update` / `job:run` /
    `job_log:list`.
  - **Verified**: `tests/test_jobs.py` (8 cases) covers two instances on one
    slot (one run, one skip), the switch removing and re-adding the APScheduler
    entry, run-now writing a log with a trace id, a failing job recorded as
    `failure` without raising, 422 on a bad crontab, an edit surviving
    `sync_jobs`, unregistered rows hidden and 404, and the four 403s without
    permissions. Total 190 passed on MariaDB and 190 passed on PostgreSQL;
    `alembic upgrade head` + `alembic check` clean on MySQL (`photinia_db_test`)
    and on a fresh PostgreSQL database (`p45_mig`); `uv run check` clean;
    `npx tsc --noEmit`, `npm run lint`, `npm test` (21 passed), `npm run build`
    and `prettier --check` on the new files pass. No browser-level check of the
    page.
  - **Deviation**: "立即执行" uses a unique slot (`manual:<uuid>`), so it is not
    deduplicated against the scheduled run — an explicit admin action should not
    be silently skipped. Only `cron` jobs can be edited; an `interval` job (none
    registered today) can only be toggled.

- **P4-10**: module packages (`module.py` + `src/modules/<name>/index.ts`).
  - **Backend**: `app/module_spec.py` defines `ModuleSpec` and the discovery.
    `install_router_module` imports every manifest first, registers its
    permissions, then imports routers and scheduled jobs in dependency order.
    Modules without a manifest keep the alphabetical order, and a dependency on
    a directory without a manifest is allowed (only the name must exist).
  - **Permissions**: `ModuleSpec.permissions` exists because `RequestPermission`
    validates in its constructor. They are registered before any router is
    imported and added to both `collect_declared_permissions` and the accepted
    set. CRUD permissions are still derived from routes and must not be
    repeated in the manifest.
  - **Seed**: `seed()` now calls each manifest's `seed` hook after the base
    rows and the permission sync, dependencies first. Hooks must be idempotent.
  - **Frontend**: `src/modules/registry.ts` collects `*/*/index.ts(x)` with
    `import.meta.glob` (eager, so registration stays synchronous);
    `src/modules/register.ts` applies locales (`addResourceBundle`),
    `fieldTypes` (P2-3) and `overrides` (P2-5) before the first render. Module
    `resources` are merged by `src/modules/merge.ts`: a name that matches a
    backend business module replaces the generated entry, a new name is added,
    and a name the base already declares is ignored. Menu visibility stays
    filtered by `resource:list` through `CanAccess`.
  - **Reference implementation**: `backend/app/modules/toy/module.py` (depends
    on `department`/`position`) and `frontend/src/modules/toy/index.tsx`
    (resource, en/zh locales, field/column overrides). The former
    `src/overrides/index.tsx` was deleted; its content moved into that module.
  - **P4-1 log pages** moved to `frontend/src/modules/logs/` and now contribute
    their three routes from the module. Their menu entries stay in
    `SYSTEM_RESOURCES` (the backend features are system modules with no
    `module.py`) and their translations stay in the JSON bundles because the
    shared `audit` keys are also used by `components/change-history`.
  - **Verified**: `tests/test_module_spec.py` (6 cases) covers dependency
    ordering, unknown dependency, cycle, discovery of `toy`, manifest
    permissions reaching `RequestPermission` and `collect_declared_permissions`,
    and the seed hook order. A throwaway `zz_probe` module directory (manifest +
    router using a manifest-declared permission) registered its route and
    permission without touching any other file, and removing the directory
    restored the previous route table. Total 196 passed on MariaDB;
    `uv run check` clean. Frontend: `src/modules/merge.spec.ts` (4 cases),
    `npx tsc --noEmit`, `npm run lint`, `npm test` (25 passed), `npm run build`
    and `prettier --check` pass. No browser-level check of the moved pages.
  - **Deviation**: the task asks modules to export `seed`, `permissions` and
    `depends_on`; `toy` only uses `depends_on`. `permissions` and `seed` are
    covered by tests and documented in `docs/modules.md` instead, because toy's
    permissions are route-derived and it has no bootstrap rows worth seeding
    into a production database.
  - **Open question (not implemented)**: per-module Alembic `version_locations`
    is described in `docs/modules.md`; every module still shares the single
    migration chain.

- **P4-11**: `python -m app.cli import-table <table> [--module] [--dry-run]`.
  - **Implementation**: `app/table_import.py` reflects with
    `inspect(connection)` inside `connection.run_sync`, so the async engine
    works without a second sync URL. It never issues DDL. The renderers reuse
    `app/scaffold.py`'s service and router templates; `models.py`, `api.py` and
    `module.py` are generated here.
  - **Mapping**: `Enum` -> `select` (values as options), `Boolean` -> `switch`,
    `Integer`/`Numeric`/`Float` -> `number`, `DateTime`/`Date`, `Text` ->
    `textarea`, `String` -> `text`; an unknown type falls back to `text` with a
    warning. Column comments become the field title (the UI label).
  - **Defaults**: literal server defaults are translated to Python defaults
    (`'draft'`, `0`, `1`, PostgreSQL casts stripped). A function default such
    as `CURRENT_TIMESTAMP` is left to the database and reported, because a
    generated form value of `None` would bypass it.
  - **Keys and mixin**: a missing or composite primary key raises before
    anything is written. A table carrying all `BaseMixin` columns reuses
    `BaseMixin`; otherwise the model is a plain `SQLModel` with its own
    primary-key field, `soft_delete: False` and `sort: []`.
  - **Foreign keys**: a single-column FK whose target is a module with a
    `<Stem>Public` model becomes a `reference` and a `module.py` `depends_on`
    entry. Any other FK stays numeric with a warning. Only the first key to a
    target becomes a reference, since a relationship name cannot bind two
    columns.
  - **Table ownership**: `_owning_module` scans `**/models.py` and refuses a
    table already mapped by another module, matching both an explicit
    `__tablename__` and SQLModel's implicit lowercase class name (position and
    department, for example, do not declare `__tablename__`).
  - **Verified**: `tests/test_import_table.py` (39 cases) covers the type map,
    enum options, unknown types, mixin reuse, plain-table rendering, comment
    titles, literal/unknown defaults, reference vs numeric FK, duplicate
    targets, unsupported keys, dry-run, overwrite refusal, explicit/implicit/
    nested ownership, and importing a generated `models.py` against the app
    package. 235 passed on MariaDB; `uv run check` clean. A dry-run against
    `position` was rejected as owned, and against `alembic_version` printed a
    plain-model module; no directory was written. No generated module was
    started against a real example table, so the acceptance scenario ("appears
    in the UI and supports CRUD") is not browser-verified.
  - **Deviation**: the generated `module.py` does not repeat CRUD permissions;
    P4-10 derives them from the routes. The task's "declare permissions" is
    therefore satisfied by the same mechanism as `toy`, and the manifest only
    records `depends_on`. The `--module` name must still be a valid module
    (lower snake case) and must not already exist.

- **P4-6**: menu management design only, in `docs/design/menu-management.md`.
  - Compares A (frontend-defined, current), B (menu metadata on `Resource`,
    `/user/me/menus`) and C (static system pages + backend-driven business
    modules), with permission model, dynamic modules, i18n, icons, route
    components, migration cost and management capability for each.
  - Records the verified constraints: `Resource` is a permission grouping
    created by `sync_permissions`; `useMenu` derives the tree from
    `meta.parent/label/icon/hide`; route components cannot come from the
    database; `business_modules` is special-cased but `system_manager` and
    `dashboard` have no `:list` rows in a fresh database.
  - Recommends A unless checkable menu configuration is required, then C as the
    cheap increment; B only when non-developers must edit menus.
  - Lists ten questions for maintainers and an estimated file list per option.
    No implementation was written.

- **P4-12**: personal access tokens and outgoing webhooks.
  - **PAT storage**: `app/modules/api_token` with `api_token`
    (`user_id, name, prefix, token_hash, expires_at, last_used_at` + mixin).
    The token is `bp_pat_` + `secrets.token_urlsafe(32)`; only the SHA-256 hex
    digest is stored. The plaintext is returned solely by
    `POST /api/user/me/tokens`; `ApiTokenPublic` has no hash field.
    `token_hash` and the request-by-request `last_used_at` are excluded from
    the audit trail; leaking either into an event would be a credential leak.
  - **Authentication**: `JwtAuthMiddleware` routes a `bp_pat_` Bearer value to
    `pat_authentication`, which then calls the shared `load_current_user`, so
    PAT and JWT enforce the same disabled/deleted checks and the same Redis
    identity cache. Permissions are the user's *current* permissions; no scope
    is stored. This is a documented limitation: a token cannot be restricted
    to a subset of its owner's access. `last_used_at` is refreshed at most once
    per `PAT_TOUCH_SECONDS` in a separate session, so a read-only request that
    never commits still records usage.
  - **Actor attribution**: a PAT request sets `request.state.actor_type =
    "agent"` and `request.state.token_name`; the audit and operation logs now
    carry `token_name`, and the operation log carries `actor_type`. The audit
    collector reads `request.scope["user"]` instead of `request.user`, because
    the PAT usage write happens before Starlette finishes authenticating and
    `request.user` would raise at that point.
  - **Endpoints**: self-service `GET/POST/DELETE /api/user/me/tokens` behind
    `AllowAuthenticated`; administrators get `GET /api/api_token`
    (`api_token:list`) and `DELETE /api/api_token/{id}` (`api_token:revoke`).
    Revoking another user's token by id through the self-service route returns
    404, so ids cannot be probed. `api_token` was added to `SYSTEM_MODULES` and
    the two actions to `CUSTOM_PERMISSIONS`.
  - **Frontend**: a fifth "Access Tokens" tab in `/profile`
    (`src/pages/profile/tokens.tsx`) lists name, prefix, created/expires/last
    used, creates with an optional expiry and shows the plaintext exactly once
    in a dialog. Both locales updated.
  - **Webhook storage**: `app/modules/webhook` with `webhook` (`url, secret,
    events`) and `webhook_delivery` (`webhook_id, event, status_code, attempt,
    error, created_at`). Both opt out of the audit trail; otherwise every
    delivery row would emit another event and loop. No management endpoint was
    added: the task only specifies the tables and delivery behaviour, and the
    UI belongs to P4-13. Rows can be seeded by hand or by a future task.
  - **Event flow**: the audit collector queues `<table>.<created|updated|
    deleted>` in `session.info` and drains it from `after_commit`, so a
    rolled-back write notifies nobody and the request never waits. Delivery
    runs in a background task per subscription. Audit masking already covers
    the P0-7 key set; `api_token.token_hash` never reaches an event.
  - **Delivery**: HMAC-SHA256 over `<unix timestamp>.<body>` in
    `X-BP-Signature: v1=<hex>` with `X-BP-Timestamp`; bounded attempts
    (`WEBHOOK_MAX_ATTEMPTS`), exponential backoff from
    `WEBHOOK_RETRY_BASE_SECONDS`, per-attempt `webhook_delivery` row,
    `WEBHOOK_TIMEOUT_SECONDS`, a response-body cap, and no redirects.
  - **SSRF guard**: only `http`/`https`; rejects credentials in the URL and any
    resolved loopback, private, link-local, multicast, reserved or unspecified
    address, including IPv4-mapped IPv6. `shortcut:` the host is resolved once
    for the check and aiohttp resolves it again, so a rebinding DNS server
    could still swap in an internal address; pinning the vetted IP is the
    upgrade path.
  - **Migration**: `a1b2c3d4e5f6` adds the three tables and the two log
    columns; verified `upgrade head`, `downgrade -1`, `upgrade head` on
    PostgreSQL. `sys_operation_log.actor_type` gets a `'human'` server default
    so the column can be added to existing rows.
  - **Verified**: MariaDB 256 passed, PostgreSQL 256 passed; `uv run check`
    clean; frontend `tsc --noEmit`, `eslint`, 25 vitest tests and
    `npm run build` pass. Tests cover one-time plaintext, PAT permissions,
    `actor_type=agent` + token name in the audit row, revocation, cross-user
    404, disabled-user 401, expiry, admin list/revoke, event emission after
    commit, hash exclusion, webhook tables not audited, retries recorded,
    signature verifiable by the receiver, and the SSRF guard.
  - **Not verified**: no browser-level check of the new tab, and no real
    external receiver; signature/SSRF are covered by tests only.

- **P4-16**: Refine v5 / React 19 migration assessment.
  - **Scope**: read-only. No dependency, lock file, config or source file was
    changed. The output is `docs/refactor/refine-v5-migration.md`.
  - **Sources**: the official 4x-to-5x guide plus the published `.d.ts` files of
    `@refinedev/core@5.0.12`, `@refinedev/mui@8.0.2`,
    `@refinedev/react-hook-form@5.0.4`, `@refinedev/simple-rest@6.0.1` and
    `@refinedev/ui-types` (versions read from npm on 2026-11-20). SDK/API claims
    are checked against those types, not against memory.
  - **Verdict**: do not migrate now. The migration touches roughly 25 frontend
    files and has two silent-regression hazards that `tsc` cannot catch: the
    data provider reads `pagination.current` (v5 sends `currentPage`, so every
    list would silently stay on page 1), and the sider renders
    `menuItem.meta?.label` (v5 puts `label` at the top level, so the menu would
    render empty). Neither is covered by an e2e test.
  - **Version decision to make later**: `@refinedev/mui` latest is 8.0.2 while
    the migration guide documents 7.x. Both need `@refinedev/core ^5`; 8.x adds
    a required `@mui/x-data-grid ^8.24.0` peer that this repository never uses.
    The document recommends 8.x for longevity and lists the 7.0.1 alternative.
  - **Unchanged APIs**: `useCan`, `useGetIdentity`, `useInvalidate`,
    `useAutocomplete` (`autocompleteProps`/`onSearch`), `useForm`'s
    `refineCore.formLoading`/`onFinish`/`saveButtonProps` and
    `useHandleNotification` all survive v5, so those call sites are not part of
    the work.
  - **Not verified**: nothing was installed or executed, so the reported
    ~40-60 type errors and the effort estimate are derived from the type
    surface, not from a real upgrade run.
- **P3-6 follow-up**: removed `@refinedev/simple-rest`.
  - **Why**: it pinned `query-string@7` -> `decode-uri-component@<=0.2.2`
    (high, no `npm audit fix`), and `simple-rest@6` still pins the same major,
    so the v5 migration would not have fixed it. The custom data provider
    overrode all eight CRUD methods; only `getApiUrl` came from the package.
  - **Change**: `getApiUrl: () => API_URL` in
    `src/providers/data-provider/provider.ts`; the two `stringify` calls use a
    local `URLSearchParams` helper
    (`src/providers/data-provider/utils/stringify.ts`, with a unit test).
    `query-string` and `decode-uri-component` are gone from the lock file.
  - **Side effect**: `axios` had only been hoisted through `simple-rest`;
    removing it broke `tsc`, so `axios ^1.21.1` is now a declared dependency
    (the audit already recommended this).
  - **Encoding check**: `URLSearchParams` writes spaces as `+` where
    `query-string` wrote `%20`. Verified against the actual backend parser:
    `QueryParams("filter=name%7C%7C%24cont%7C%7C%E5%BC%A0+%E4%B8%89")`
    returns `name||$cont||张 三`, and `sort=id%2CASC` returns `id,ASC`.
  - **Verified**: `npx tsc --noEmit`, `npm run lint`, 28 vitest tests (3 new)
    and `npm run build` pass. No browser-level check of the list filters yet.
- **P4-7 数据权限实现**（设计已于 2026-11-20 在 `docs/design/data-scope.md`
  标记 `APPROVED`，§8 六个问题按推荐拍板）。
  - **实现边界**：只有混入 `OwnedMixin` 的模型受范围控制。`user` / `role` /
    `department` 等系统模块虽然也有 `department_id`，但未声明 opt-in，行为不变。
  - **偏离设计的两点**（设计 §8 末尾已同步）：
    1. 是否受控由**模型**类属性 `__data_scope__` / `__data_scope_owner_field__`
       声明，而不是每个 Service 写一个属性。这样「继承 `OwnedMixin` 即生效」
       无需额外接线；日志表把归属列覆写为 `user_id`。
    2. 归属戳在 `ServiceBase._create_one_entity` 里写入
       `request.state.auth_persist`，与设计 §5.4 用的是同一个 better_crud
       机制，但不需要每个模块在 `@crud(auth=...)` 里配置，动态模块自动获得。
  - **404 而不是 403**：越权行在 `_get` 里查不到，详情/更新/删除/恢复统一返回
    404，不泄露记录是否存在。
  - **顺带修复**：`IntNameEnum` 定义了 `__eq__` 导致 `__hash__` 变 `None`，
    范围集合无法使用；补了 `__hash__`（按 `value`），否则任何枚举都不能放进
    set。
  - **角色有效性**：`RolePublicWithoutActions` 增加 `expiry_at`，过期的角色不会
    再通过身份缓存扩大数据范围；`CurrentUser` 增加 `department_path`（随 P1-2
    缓存），`DEPARTMENT*` 范围不再每次查询多一次往返。
  - **缓存兼容**：升级瞬间 Redis 里的旧身份没有 `department_path`，
    `DEPARTMENT*` 范围会 fail-closed；重新登录或等
    `JWT_USER_REDIS_EXPIRE_SECONDS` 到期即恢复。不需要清库。
  - **`scope` 参数**：`build_query` / `get_list` / `get_paginated_list` /
    `get_one` 都新增 `scope: bool = True`，内部调用点需要全量数据时显式传
    `False`。当前受控模型只有 `toy` 与两张日志表，没有内部调用点命中，故本次
    没有传 `False` 的地方；`ServiceBase.get()`（登录、日志回填、角色授权）
    保持完全不过滤。
  - **存量数据回填（一次性运维脚本，不放进迁移）**：
    `created_by IS NULL` 的行只对 `ALL` / 超级用户可见。若希望把这些行归给
    某个管理员，在业务低峰执行
    `UPDATE toy SET created_by = <admin_id> WHERE created_by IS NULL;`
    （按表逐一执行；`department_id` 已有业务含义，不回填）。
  - **测试夹具**：`tests/conftest.py` 的 `make_user` 默认 `data_scope=ALL`，
    使与 P4-7 无关的既有测试保持原有可见范围；`tests/test_data_scope.py`
    显式传四种范围。测试清理时需要先把 `department.parent_id` 置空，否则
    自引用外键阻断 `DELETE FROM department`。
  - **迁移**：`20261120_b2c3d4e5f6a7_data_scope.py`（`role.data_scope` 默认 4、
    存量角色回填 1，`toy.created_by` + 外键 + 索引）。`tests/snapshots/*`
    已用 `UPDATE_SNAPSHOTS=1` 重建；DDL 里 `toy` 因新增指向 `user` 的外键，
    在 `sorted_tables` 中整体后移，属于预期噪音。
  - **验证**：MariaDB 272 passed、PostgreSQL 272 passed；`uv run check` 通过；
    前端 `tsc` / `lint` / 28 vitest / `build` 通过。迁移在 PostgreSQL 与 MariaDB
    各跑了一次 upgrade → downgrade → upgrade，`alembic check` 两个方言都是
    "No new upgrade operations detected"（即迁移与模型无漂移）。MariaDB 第一次
    downgrade 失败的原因是先删索引后删外键（外键仍依赖该索引），已把 downgrade
    顺序改为先删外键；这是实测才发现的顺序问题。
- **P4-14 错误码国际化**。
  - **字段名**：响应里的 `code` 已经是 HTTP 状态码，不能再复用，业务码落在
    新增的 `error_code`（成功响应为 `null`）。`msg` 原样保留，旧客户端不受影响。
  - **单一来源**：`app/exception/codes.py:ErrorCode`（StrEnum）列出全部码；
    异常基类 `BaseExceptionMixin` / `HTTPError` 各带一个可选 `error_code`，
    处理函数透传到响应。
  - **覆盖范围**：认证（凭证/验证码/未激活/锁定/未登录/令牌过期/令牌无效）、
    权限拒绝、限流、角色不存在、头像非法。校验错误与其余 4xx/5xx 保持不变
    （没有码时前端回退 `msg`）。
  - **登录异常链**：`AuthService.login` 原来把 `AccountLockError` 统一转成
    `BadRequestError`，状态码仍是 400；本次只是把 `error_code` 一起带过去，
    状态码行为未改。
  - **前端唯一翻译点**：`src/libs/axios.ts` 的响应拦截器里
    `translateError(error_code, msg)`，优先 `t("errors.<code>")`，`i18n.exists`
    为假时回退 `msg`，最后兜底 `Request failed`。登录页、列表页通知、表单错误
    都经过这里，不需要逐页改。
  - **顺带修掉的 bug**：拦截器原本读 `data.message`，后端返回的是 `msg`，
    所以所有错误提示都显示 "Request failed"；`transformHttpError` 又把已经是
    `HttpError` 的对象当 axios 错误再转换一次，把 `message` 抹成 `undefined`
    （create/update/delete 路径）。两处都改为识别真实结构。
  - **时间字段（只核对，未改）**：实测 `ResponseModel` 序列化出
    `"2026-11-20T10:00:00"`（ISO 8601，**无时区偏移**）。
    `ResponseModel.model_config.json_encoders` 只作用于顶层模型，嵌套 DTO
    用自己的序列化器，所以那个 lambda 目前是死代码；`settings.DATETIME_TIMEZONE`
    也没有任何读取点。前端用 `dayjs` / `new Date` 解析，会把无偏移字符串当作
    浏览器本地时间，对非 `Asia/Shanghai` 的用户有偏差。
    修正需要给所有 Public DTO 一个共同基类或列级 `TypeDecorator`，是跨模块改动；
    本次不动，建议单独排期。用户级时区偏好同理，仅作建议。
- **P4-15 多标签页与主题色**。
  - **无新依赖**：`src/contexts/tabs.tsx` 用 React Context + `sessionStorage`。
    存储键 `openTabs`，开关键 `tabsEnabled`（缺省开启），上限 `MAX_TABS = 10`。
  - **标签身份**：`pagePath()` 把 `/users/edit/3` 归并到 `/users`，所以列表、
    新建、编辑共享一个标签；每个标签记住最后访问的完整 `href`（含查询串）。
  - **状态保留**：列表页的筛选/分页/排序由 Refine `useTable` 写进 URL，
    `syncWithLocation` 取自 `<Refine options={{ syncWithLocation: true }}>`，
    已确认（`useSyncWithLocation` 读取 Refine 上下文）。因此切换标签就是回到
    该标签保存的 `href`，筛选条件随之恢复。React 没有 keep-alive，组件内部
    未同步到 URL 的临时状态不会保留。
  - **刷新当前页**：`navigate(0)` 整页重载。没有 keep-alive 时这是唯一诚实的
    「刷新」，也是最小实现。
  - **关闭标签**：优先右侧邻居，没有则左侧，最后兜底 `/`（纯函数
    `neighborHref`，单测覆盖）。
  - **主题色**：`localStorage.primaryColor` 保存十六进制色值，空串表示默认；
    `ColorModeContextProvider` 用 `createTheme(base, { palette: { primary: { main } } })`
    在亮/暗两套基主题上各套一次，所以暗色模式同样生效。预设 6 色在
    `src/theme.ts:PRIMARY_COLORS`。
  - **入口**：个人中心新增「偏好设置」页签（`src/pages/profile/preferences.tsx`），
    含主题色选择和多标签页开关。
  - **标签文案**：取 `useMenu()` 的 `label`（与侧边栏一致，随语言切换），
    菜单里没有的页面回退显示路径。

## Phase 5 preflight discrepancies (2026-11-21)

Full check in `docs/refactor/phase5-preflight.md`. Mismatches between the Phase 5
document and the current code:

| Document claim | Current code | Handling |
|---|---|---|
| §8 V3: `get_paginated_list(include_deleted=True)` effect to confirm | `ServiceBase.build_query` skips the `expiry_at` filter when `include_deleted=True`, so that helper does return soft-deleted rows; its only caller is the login-log list (`user/api.py:148`) | P5-4 adds a regression test for ordinary list/detail before building the recycle bin |
| §8 V4: `requirements` has no `xlsxwriter` / `openpyxl` | `pandas==2.3.3` and `xlsxwriter==3.2.0` are declared (pyproject + requirements), but `app/utils/exporter.py` still has no importer | P5-5 replaces the module and decides on dropping the two deps |
| §8 V7: `get_model_field` has no whitelist | CF-S added `_assert_queryable_field` (columns/relationships + denylist) in `ServiceBase.get_model_field` | Dashboard/export/search still carry their own field allowlists; CF-S does not cover them |
| §3.7: outbound HTTP goes through `app/utils/safe_http.py` (or C15 equivalent) | SSRF checks exist only inside `webhook/dispatcher.py` (`_is_blocked`, `_ensure_safe_url`); there is no reusable helper | P5-6 extracts it into `app/utils/safe_http.py` first, keeping current behaviour and tests |
| §9: runtime custom fields are out of scope | CF-1..CF-3 are already merged locally (`custom_data`, `visible_keys`, write path) but CF-4 read-path stripping is not | §6 custom-field rules apply to P5-4..P5-9 read paths; they must call `visible_keys` themselves |

## P5-1 notes (event bus)

- Automatic events reuse the audit collector's `before_flush`/`after_flush`
  capture: the outbox row is inserted in the same transaction as the business
  change, inside the same savepoint as the audit row. A failed outbox insert is
  logged and swallowed so the business write still commits (same policy as the
  audit trail).
- The webhook dispatcher (`webhook/dispatcher.py`) is unchanged. Its events are
  still scheduled from `after_commit`; migrating webhook rules to outbox
  subscribers is a follow-up, as the Phase 5 document requires.
- `sys_event_outbox` has no `BaseMixin` (no soft delete/valid_state): rows are
  infrastructure, excluded from audit and from `ServiceBase`'s soft-delete views.
- Test runs set `EVENT_DISPATCHER_ENABLED=false`; otherwise the lifespan poller
  would consume events while tests assert on them.
- Claiming uses `FOR UPDATE SKIP LOCKED` on MariaDB/MySQL/PostgreSQL; SQLite
  (unit-only) takes the plain claim path because it has no row-level locking.
- `publish()` writes into the middleware session by default; background code
  must pass its own session, because there is no request context to borrow.

## P5-2 notes (task queue)

- The queue is a table plus worker loops; no broker. Claiming uses
  `FOR UPDATE SKIP LOCKED` (SQLite falls back to a plain claim, tests only).
- `max_attempts` is copied onto each row at enqueue time so a redeploy that
  removes a task implementation can still fail the row deterministically.
- Cancellation is cooperative: the worker's lease renewal refreshes a cached
  flag every `TASK_LOCK_SECONDS / 3`; a task that does not call
  `ctx.cancel_requested()` runs to completion. The document allows
  "cancellation at the next checkpoint"; this is that checkpoint model.
- Progress writes open their own session, so a task can update progress while
  its worker row is otherwise idle. From executor threads the task uses
  `progress_threadsafe`.
- Result files go through `StorageBackend.save`; the retention job deletes the
  file and clears `result`, keeping the row for the history.
- `task.succeeded` / `task.failed` are published in the same transaction that
  finishes the row (P5-1 outbox).
- Tests set `TASK_WORKER_EMBEDDED=false`; the embedded worker would race the
  explicit `run_once()` calls.

## P5-4 notes (recycle bin)

- Which modules get a recycle bin is derived at runtime from `get_crud_routes()`
  (entity has `expiry_at`, not excluded). `collect_declared_permissions()`
  calls `register_recycle_permissions()` first, so startup, the CLI and tests
  see the same set and `{module}:recycle|restore|purge` are created for every
  eligible feature.
- `ServiceBase._get` now hides soft-deleted rows (detail and update paths). The
  earlier assumption that BetterCRUD already filtered them was wrong: a deleted
  toy was still readable at `/api/toy/{id}` before this change.
- Restore/purge set an audit action override (`set_audit_action`) because the
  collector normally records update/delete. Restore only changes `expiry_at`,
  which is in the audit exclusion list, so the collector synthesises a
  `{"field": "expiry_at"}` entry when an override is present.
- Purge writes an ORM delete inside a savepoint so foreign-key failures become
  per-row `in_use` results instead of failing the whole batch. No cascade.
- The recycle list is hand-built (page/size + `build_query`) because
  `get_paginated_list` returns a bare list when fastapi-pagination params are
  absent; the project's list route does not rely on that helper.
- `toy.deleted` events through the Core batch-update path had a nested-savepoint
  conflict (`MissingGreenlet`); the outbox insert is now skipped inside the
  already-open async savepoint.

## P5-5 notes (import/export)

- `Field(..., exportable=False)` is exposed as `exportable` in the UI schema
  (contract v1 gains one boolean per field). `app/utils/exporter.py` was deleted
  together with the `pandas` / `xlsxwriter` dependencies, as the Phase 5
  document allows after confirming there were no callers.
- Export runs as a task, so there is no request context: `scope_condition()`
  returns `None` and **data scope is not applied**. Only `{module}:export` is
  checked. Documented as a known limit; rebuilding a synthetic request is the
  follow-up.
- `all_or_nothing` is not transactional: rows are created through
  `crud_create_one`, which commits per row, so a later failure cannot roll back
  earlier rows. The task stops at the first failure and reports the rest as
  skipped.
- Export rows are accumulated before writing the workbook (openpyxl write-only
  mode still receives an in-memory iterable) — peak memory is bounded by
  `EXPORT_MAX_ROWS`, not constant.
- Preview uses the create DTO for validation and stores normalized rows as a
  JSON file through the storage abstraction, with the owner and module embedded;
  commit re-checks both before queueing.
- `defusedxml` is installed so openpyxl rejects entity-expansion payloads and
  the zip pre-check caps entry count and uncompressed size.
- Template labels are English field labels (no request locale at task time);
  select dropdown validation and external-link stripping are follow-ups.

## P5-6 notes (notification centre, core)

- Implemented: in-app notifications, rules/templates/preferences/delivery
  ledger, event subscriber with `{entity}:show` filtering, idempotent delivery,
  safe template rendering/link validation, own-only API, password-changed event,
  header bell and `/notifications` page (polling).
- Not implemented yet: email/Webhook channels, Fernet-encrypted channel config,
  channel test endpoint, SSE/Redis fan-out, retention/cap jobs, preferences UI.
  This is an explicit partial delivery for P5-6; the module doc lists the gaps.
- Recipient permission filtering is a SQL approximation over active roles; it
  does not include data-scope visibility (C13), which the Phase 5 document asks
  for when data scope exists.
- Defaults are inserted by a scheduler start task, so a request before the first
  scheduler start has no rules. Seeding is idempotent.
- `UserService.update_password` gained a publish call in the same transaction;
  the `recipient_id` dynamic recipient keeps admin resets pointed at the target
  user rather than the acting admin.

## P5-7 notes (record activity)

- Implemented: comments (one reply level, soft delete), attachment links, merged
  audit + comment timeline, label lookup from the list schema, redacted
  `password` / `custom_data` changes, mention validation with `ignored_mentions`,
  author edit window, moderator delete, rate limit, events, edit-dialog panel.
- Mention permission filtering checks `{module}:show` via role SQL; it does not
  additionally check data-scope visibility of the record (documented gap).
- The frontend panel renders changes/comments and posts comments; mention
  autocomplete, attachment upload and edit/delete buttons are still missing
  (API supports the first two).
- Timeline cursor is the ISO timestamp; ties within the same second can skip or
  repeat an entry between pages.

## P5-8 notes (dashboard)

- Backend core: validated configs, permission check, service-layer aggregation,
  per-user Redis cache, truncation, MySQL/date_trunc dialect switch. Frontend:
  12-column grid with registered widget types and @mui/x-charts; layout stored
  in localStorage because saved-dashboard CRUD is not wired.
- `DashboardQueryTimeout` is a setting only; `asyncio.wait_for` cancellation was
  not implemented (MySQL closes the connection on cancel).
- Migration `d1e2f3a4b5c6` could not be replayed on the two migration test DBs
  because an earlier partial run left `dashboard` without `dashboard_widget`.
  Dropping those test tables needs confirmation.

## P5-9 notes (search)

- Backend: `searchable` field metadata, `/api/search` with permission filtering,
  literal `%/_`, per-module 5 rows / 1.5 s, `partial` flag, rate limit, no query
  logging. Frontend: command registry + Cmd/Ctrl+K palette with debounce/abort
  and keyboard navigation.
- Search uses `SessionLocal` (so it works outside a request); data scope still
  applies in HTTP because `build_query` reads `get_request()`.
- The palette has commands + records; the page fuzzy-match section and built-in
  commands are not done.

## Follow-up round (2026-11-22)

- P5-8: added saved dashboards (`/api/dashboards`, ownership + default rules,
  `dashboard:manage_default`), a seed for the system default dashboard and the
  366-bucket guard. `_bucket` now takes the session because `db.session` raises
  outside a request, which made every date-bucket widget fail under a direct
  service call. `layout` is still stored but not rendered.
- P5-5: export tasks carry `user_id` and re-enter the request context so data
  scope applies; `all_or_nothing` imports use the service layer's
  `_create_one_entity`/`_update_one_entity` (flush only) and commit once, so a
  failing row rolls back the whole file. Export only `selectinload`s real
  relationships (`department_id` is a column and used to raise
  `LoaderStrategyException`).
- P5-6: retention job (`notification.purge`, 90 days + 1000/user), browser SSE
  consumer with backoff, preferences UI, and recipient filtering by data scope.
  Streams above `NOTIFY_MAX_STREAMS_PER_USER` close the oldest stream.
- P5-7: timeline cursor is now `{created_at}|{last_audit_id}|{last_comment_id}`;
  the old timestamp-only cursor skipped rows that shared a second and
  `next_cursor` was never set when both sources overflowed one page. The panel
  gained filter tabs, load-more, @mention autocomplete, attachments, and
  edit/delete. Mentions (both on create and in `mentionable`) also check the
  recipient's row-level data scope for the record, and change entries resolve
  foreign-key ids to display names (≤ 100 per page).
- P5-9: custom fields are searchable when the definition is `searchable` and
  readable; the dialect branch was dropped because
  `custom_data[key].as_string()` compiles correctly on both databases.
- Tests added: import/export rollback + export scope, notification data scope +
  retention, activity same-second paging + attachment ownership, dashboard
  bucket cap + seed, search custom fields, palette keyboard flow, activity panel
  XSS/mention.
- The `ModuleSpec.seed` contract now returns `bool` (True when it inserted
  rows) so `python -m app.cli seed` keeps an accurate idempotency report; the
  dashboard seed is the first implementation.
- Search module selection was async so a module with only searchable custom
  fields (no built-in searchable field, e.g. `toy`) is reachable at all.

## Follow-up round 2 (2026-11-22)

- P5-6: SSE streams now register in a per-user Redis sorted set; over
  `NOTIFY_MAX_STREAMS_PER_USER` the oldest stream is closed (control channel
  `notify:control:{user_id}`) instead of returning 429. Each 15 s heartbeat
  revalidates the token/PAT and account state, so an expired session or a
  disabled user ends the stream. `/api/notification/stream` is excluded from
  operation logging.
- P5-5: previews are stored under `import-preview/` with an `expires_at`; an
  expired preview is rejected at commit and the daily 04:40 job removes files
  older than `EXPORT_FILE_RETENTION_HOURS`. Storage gained an optional prefix
  and a `list()` method (local mtime, S3 `LastModified`). Imports also resolve
  single foreign keys by display name: a pure number is the id, anything else
  is matched against `__display_field__` (or the target's first text list
  column); unknown and ambiguous names become row errors.
- P5-8: the dashboard has a view/edit mode: `Edit` reveals the add, save, reset
  and per-widget size/move/remove controls, `Done` hides them. The editor can
  change an existing widget size as well as add, reorder, remove and save, and
  builds `filter` rows over the module schema's fields and the whitelisted
  operators; Vitest covers add/reorder/save, a filter condition, the hidden edit
  controls and the error placeholder. Module, aggregate, field, date bucket and
  table columns come from the UI schema instead of free text; there is still no
  drag and drop. `widget_data` is guarded by the shared limiter (60/min per
  user; `rate_limit(..., per_user=True)`).
- P5-9: `SEARCH_MAX_MODULES` moved to settings; the palette adds "New <module>"
  commands when the identity has `{module}:create`. It now groups Pages/
  Records/Actions, highlights the first match, shows a loading bar, and exposes
  `role="listbox"` / `aria-activedescendant` with full labels for assistive
  technology.
- P5-5: exports stream 1000-row batches into the write-only xlsx sheet or the
  CSV buffer instead of collecting every row; a test asserts the keyset
  pagination yields `[1000, 1]` for 1001 rows. The export dialog gained a
  column picker; the import dialog downloads the template and selects
  `skip_invalid` / `all_or_nothing`. The xlsx template adds an inline dropdown
  for select options.
- Follow-up: the search, dashboard and comment limiters key on the user id
  (`per_user=True`) instead of the client IP, and a search `q` shorter than two
  characters after trimming returns 400 from the handler rather than a 422 from
  FastAPI validation.
- Follow-up (RuoYi borrowings): announcements (`sys_announcement` +
  read receipts, scope all/department/users, `announcement.published` events),
  a read-only monitor module (server + Redis INFO, `monitor:view`), enum
  dictionary fields (`status`/`is_default`/`tag`, single-default enforcement,
  frontend `DictLabel`), `Field(sensitive=True)` response masking in
  `ResponseModel` (user email/phone first; owner keeps their own values;
  sensitive fields also leave the UI schema for export exclusion), a
  `repeat_submit` guard (Idempotency-Key or body hash) on comment creation
  and import commits, and job rows now preview `next_run_at` with cron
  presets in the edit dialog.
- Workflow engine: deferred pending analysis. Options are an external
  Flowable service over REST (as in the local `winking/iam` reference, whose
  `approval_flow` domain wraps Flowable with BPMN extension properties for
  approver rules) versus a Warm-Flow-style table-driven engine inside this
  repo. RuoYi itself ships no workflow; its Flowable forks embed the Java
  engine in-process, which does not map to this Python monolith. Decision
  recorded before any implementation.
