# Import / export centre (P5-5)

Exports run as background tasks; imports go template → upload → preview →
commit. Both reuse the CRUD service layer and the task queue.

## Export

`POST /api/export/{module}` with:

```json
{"format": "xlsx", "scope": "filtered",
 "query": {"s": "...", "sort": ["id,DESC"]},
 "ids": null, "columns": null}
```

- Permission `{module}:export`.
- Queues `export.module` on the task queue and returns `{task_id}`.
- Columns come from the list UI schema where `exportable` is true (the
  `Field(..., exportable=False)` flag hides a field from templates, exports and
  the column picker).
- `s` and `sort` are the same values the list sends, parsed with BetterCRUD's
  helpers.
- xlsx uses openpyxl write-only mode; CSV is UTF-8 with BOM.
- Every string cell that starts with `=`, `+`, `-`, `@`, tab or CR is prefixed
  with `'` (both formats) to neutralise formula injection.
- More than `EXPORT_MAX_ROWS` (default 100000) fails the task with a hint to
  narrow the filter.
- The result file is stored through `StorageBackend` and downloaded from
  `/api/task/{id}/result`.

## Import

1. `GET /api/import/{module}/template?format=xlsx|csv` (permission
   `{module}:import`). The xlsx template has a visible `data` sheet, a hidden
   `fields` sheet (key/label) and a `readme` sheet. Select dropdown validation
   is not generated yet.
2. Upload via `POST /api/attachment_file/upload` (`.xlsx` / `.csv`, at most
   `IMPORT_MAX_FILE_MB`, default 10).
3. `POST /api/import/{module}/preview` with `{attachment_id}`. The file is
   parsed with openpyxl (`read_only`, `data_only`) after a zip-bomb pre-check,
   or decoded as UTF-8 (BOM) with GBK fallback for CSV. Every row is validated
   with the module's create DTO; the first 50 errors come back with row/column.
   Normalized rows are stored as a JSON preview file; the response carries
   `preview_key`.
4. `POST /api/import/{module}/commit` with `{preview_id, mode, on_duplicate}`.
   Ownership and module are checked against the preview file before queueing
   `import.module.commit`.

Duplicate detection uses the model convention `__import_key__`; without it
`on_duplicate` only supports `error`. Display names for foreign keys use
`__display_field__` on the related model when exporting.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `EXPORT_MAX_ROWS` | `100000` | Export fails above this row count |
| `IMPORT_MAX_ROWS` | `10000` | Preview rejects larger files |
| `IMPORT_MAX_FILE_MB` | `10` | Upload size limit |
| `EXPORT_FILE_RETENTION_HOURS` | `24` | Documented window; task result cleanup uses `TASK_RESULT_RETENTION_HOURS` |

## Frontend

The module registers list toolbar actions "Export" (when `ctx.can("export")`)
and "Import" (when `ctx.can("import")`). Export offers format and
current-filter/selected rows; import uploads, previews counts and the first
errors, then queues the commit. Progress and download are shown by the header
task indicator (P5-2).

## Known limits

- The export task runs without a request, so the data scope of the requesting
  user is **not** applied; only the `{module}:export` permission is checked.
  Rebuilding the caller's request context is required before this is used with
  row-level scopes.
- `all_or_nothing` stops at the first failure but does not roll back rows that
  were already created, because each row goes through
  `crud_create_one` (which commits). Use `skip_invalid` for now.
- Rows are accumulated in memory before writing the workbook; peak memory grows
  with the export size (bounded by `EXPORT_MAX_ROWS`).
- Foreign-key display names are only resolved when exporting through a
  relationship; imports accept ids, not names.
- Select/enum labels and dates are passed through as cell text; date parsing
  relies on the create DTO.
- Preview files are not garbage-collected yet (only task result files are).
