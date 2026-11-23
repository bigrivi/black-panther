# Dashboard widgets (P5-8)

Declarative, single-module widgets. No raw SQL: configs are validated against
the module UI schema, operators are whitelisted and aggregation runs through the
module service layer.

## Backend

- Tables: `dashboard`, `dashboard_widget` (migration `d1e2f3a4b5c6`).
- `POST /api/dashboard/widget_data` accepts `{widget_id}` or `{config}`.
  - `{module}:list` is required; otherwise `{"status": "forbidden"}` with no data.
  - `config`: `module`, `filter[{field, op, value}]`, `aggregate{fn, field?}`,
    `group_by{field, bucket?}`, `limit ≤ 50`.
  - `sum`/`avg` only on numeric fields; date buckets only on date fields;
    buckets: day/week/month/year (`DATE_FORMAT` on MySQL/MariaDB,
    `date_trunc` on PostgreSQL).
  - Soft-deleted rows are excluded; data scope applies when a request user is
    present. Results are cached per user + config hash for
    `DASHBOARD_CACHE_TTL_SECONDS`.
- Settings: `DASHBOARD_CACHE_TTL_SECONDS`, `DASHBOARD_QUERY_TIMEOUT_SECONDS`
  (both enforced with `asyncio.wait_for`).
- `POST /api/dashboard/widget_data` is limited by the shared limiter to 60
  requests per minute; the limiter keys on the client IP (same helper as the
  global search endpoint).
- Time series (`group_by.bucket`) is rejected above 366 buckets.
- Saved dashboards: `GET/POST /api/dashboards`, `PUT/DELETE /api/dashboards/{id}`
  (`dashboard:list/create/edit/delete`; editing someone else's needs
  `dashboard:manage_default`). The list returns the caller's dashboards plus the
  system default (`owner_id IS NULL`). Marking one default clears the caller's
  other defaults.
- Seed (`python -m app.cli seed`) creates one system default dashboard with user
  and role counters plus a recent-audits table; it is idempotent.

## Frontend

`/` renders a 12-column CSS grid. Widgets are registered through
`registerWidgetType` (P5-3): `metric`, `bar`, `line`, `pie`, `table` with
`@mui/x-charts`. The editor loads modules from `GET /api/schema` and fields from
the selected module's list schema: aggregate functions, numeric-only fields for
`sum`/`avg`, group field plus a date bucket when the field is a date, and a
multi-field picker for `table` (up to 8). Widget filters are added as rows:
field, one of the whitelisted operators, and a value (omitted for `isnull` /
`notnull`). The page starts in view mode: a toolbar `Edit` / `Done` toggle
reveals the add, save, reset and per-widget size, move and remove controls. It
also has an auto-refresh selector (off/30s/60s).
`localStorage["dashboard.widgets"]` stays as the offline layout. Forbidden
modules show a "No permission" placeholder, failed requests show an error
placeholder.

## Not implemented

- The `layout` JSON is stored but not read back; sizes live on widgets only.
- Filter values are sent as text; the backend coerces them to the column type
  (`in` / `between` take comma-separated values).
- Ordering uses up/down buttons, not drag and drop.
- Themed `@mui/x-charts` uses MUI palette colors only.
