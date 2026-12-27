# Recycle bin (P5-4)

Soft-deleted CRUD rows (`expiry_at` set) are listed, restored or purged per
module. The normal list/detail never shows them.

## Which modules?

Every CRUD feature whose entity has `expiry_at` and was not excluded:

- `settings.RECYCLE_BIN_EXCLUDE` defaults to `resource`, `action`, audit/event/
  task/log modules and joins.
- A model can opt out with `__recycle_exclude__ = True`.
- `{module}:recycle`, `{module}:restore` and `{module}:purge` are registered
  dynamically by `sync_permissions` for each remaining feature.

## API

| Endpoint | Permission | Behaviour |
|---|---|---|
| `GET /api/recycle_bin/{module}` | `{module}:recycle` | Deleted rows only; same `s`, `sort`, `page`, `size` as the normal list; each item adds `deleted_at` / `deleted_by` |
| `POST /api/recycle_bin/{module}/restore` | `{module}:restore` | Body `{ids: []}`; returns `{restored: [], failed: [{id, code, message}]}` |
| `POST /api/recycle_bin/{module}/purge` | `{module}:purge` | Body `{ids: [], confirm_count}`; `confirm_count` must equal the id count |

Failure codes: `not_found`, `unique_conflict`, `parent_deleted`, `in_use`.
No cascade restore or delete; a parent must be restored first. At most
`RECYCLE_BIN_MAX_BATCH` ids per call (default 200).

Restore and purge run through the module's service layer: data scope, hooks and
the audit trail apply. Audit actions are `restore` / `purge`; events
`{module}.restored` / `{module}.purged` go through the outbox.

## Automatic cleanup

`recycle_bin.purge_expired` runs daily at 02:00 and hard-deletes rows whose
`expiry_at` is older than `RECYCLE_BIN_RETENTION_DAYS` (default 30; `0` keeps
them forever). It processes at most 1000 rows per module, skips excluded
modules and skips rows still referenced by a foreign key.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `RECYCLE_BIN_MAX_BATCH` | `200` | Ids per restore/purge call |
| `RECYCLE_BIN_RETENTION_DAYS` | `30` | Age before automatic purge; 0 disables |
| `RECYCLE_BIN_EXCLUDE` | system/log modules | Features without a recycle bin |

## Frontend

The module registers a list toolbar button for modules where
`ctx.can("recycle")` is true and the route `/{module}/recycle`. The page reuses
the list UI schema columns, adds deleted time/author, supports batch restore and
a purge dialog that requires typing the selected row count. It is not added to
the menu.

## Known limits

- Deleted rows are always excluded from detail responses now
  (`ServiceBase._get`), so an ordinary detail URL cannot reveal one.
- `deleted_by` comes from the newest `delete` audit row; rows deleted before the
  audit trail existed show `null`.
- Purge failures for foreign keys are reported per row; there is no cascade.
