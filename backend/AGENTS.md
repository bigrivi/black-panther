# Backend AGENTS.md

Rules for FastAPI + SQLModel + BetterCRUD backend work (`backend/`).

## Layout

```ini
main.py                 # FastAPI app + lifespan (scheduler, redis, permission sync)
app/registrar.py        # middleware + router registration
app/config/settings.py  # pydantic-settings, all env vars
app/common/             # cross-module: models mixin, response schema, security (jwt), depends
app/extensions/         # redis, logger (loguru), scheduler, file_storage, crud
app/middleware/         # jwt auth, request context/trace id, operation log, sqlalchemy session
app/modules/<name>/     # business modules
migrations/             # Alembic migrations (schema source of truth)
alembic.ini             # Alembic config; the URL comes from settings.DATABASE_URL
app/database/seed.py    # base data + admin account (`python -m app.cli seed`)
```

## Module anatomy

Every module under `app/modules/<name>/` follows:

- `models.py` — SQLModel tables + Public/Create/Update schemas. Tables mix in `app/common/model/mixin.py:BaseMixin` (id, created/updated, valid_state).
- `api.py` — route functions on a plain `APIRouter`; response type `ResponseModel[...]` via `response_base.success(data=...)`; auth-protected routes declare `dependencies=[DependsJwtAuth]`.
- `router.py` — registers the api router:

  ```python
  from .api import router
  from app.registrar import register_router


  @register_router("/user", ["user"])
  def setup():
      return router
  ```

  Routers are auto-discovered from `app/modules/*/router.py` by `app/__init__.py:install_router_module` — no manual import needed.
- `service.py` — subclass `ServiceBase` from `app/common/service/base.py`; hook `on_before_create` etc. for pre-write logic.

## Rules

- Access config only through `app.config.settings`, never `os.getenv` in modules.
- Use `app/extensions` (redis_client, logger, scheduler) — do not create ad-hoc connections.
- Errors: raise typed exceptions from `app/exception/errors.py`; handlers in `app/exception/exception_handler.py` translate them to responses. Do not return error payloads manually.
- Requests with side effects that need auditing: add `@operation_log("desc", OperationType.X)` on the api function.
- New settings fields: add to `Settings` with a default; document in `.env.example`.
- Primary keys are DB autoincrement BIGINT. Do not introduce snowflake/uuid ids without an explicit requirement.
- Format/lint/typecheck/test before finishing: `uv run check`, `uv run test`.
- Simplification discipline: refine only code touched in the current task; never change behavior while simplifying; avoid nested ternaries, dense one-liners and clever tricks; prefer early returns and explicit code over compact code.
