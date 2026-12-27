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
   `fields` sheet (key/label/type) and a `readme` sheet. Select fields get an
   Excel dropdown over their option values (inline list; skipped when a value
   contains a comma or quote or the list exceeds 255 characters).
2. Upload via `POST /api/attachment_file/upload` (`.xlsx` / `.csv`, at most
   `IMPORT_MAX_FILE_MB`, default 10).
3. `POST /api/import/{module}/preview` with `{attachment_id}`. The file is
   parsed with openpyxl (`read_only`, `data_only`) after a zip-bomb pre-check,
   or decoded as UTF-8 (BOM) with GBK fallback for CSV. Single-reference
   columns accept an id or a display name: a pure number is used as the id,
   anything else is matched against the target's display field (declared
   `__display_field__`, else its first text list column). An unknown or
   ambiguous name is a row error with the row/column, and that row is skipped.
   Every remaining row is validated with the module's create DTO; the first 50
   errors come back with row/column. Normalized rows are stored as a JSON
   preview file; the response carries `preview_key`.
4. `POST /api/import/{module}/commit` with `{preview_id, mode, on_duplicate}`.
   Ownership and module are checked against the preview file before queueing
   `import.module.commit`.

Duplicate detection uses the model convention `__import_key__`; without it
`on_duplicate` only supports `error`. Display names for foreign keys use
`__display_field__` on the related model when exporting; imports fall back to
that model's first text list column.

## Settings

| Setting | Default | Meaning |
|---|---|---|
| `EXPORT_MAX_ROWS` | `100000` | Export fails above this row count |
| `IMPORT_MAX_ROWS` | `10000` | Preview rejects larger files |
| `IMPORT_MAX_FILE_MB` | `10` | Upload size limit |
| `EXPORT_FILE_RETENTION_HOURS` | `24` | Documented window; task result cleanup uses `TASK_RESULT_RETENTION_HOURS` |

## Frontend

The module registers list toolbar actions "Export" (when `ctx.can("export")`)
and "Import" (when `ctx.can("import")`). Export offers format, current-filter or
selected rows and a column picker fed by the list UI schema (`exportable`,
`readOnly` are honoured); unchecked columns send `columns`, all checked sends
nothing. Import downloads the xlsx template, uploads, previews counts and the
first errors, then picks `skip_invalid` or `all_or_nothing` before queueing the
commit. Progress and download are shown by the header task indicator (P5-2).

## Known limits

- Rows are read in 1000-row batches and passed straight to openpyxl's write-only
  sheet or the CSV buffer, so the row set is never held as a list. The encoded
  file is still assembled as one bytes object for storage, so peak memory
  tracks the output size (bounded by `EXPORT_MAX_ROWS`). Without an explicit
  sort the batches use keyset pagination on the primary key; with a sort they
  use offset pagination, which gets slower on deep pages.
- Imports accept foreign-key ids or display names (not for `referenceArray`
  columns); select/enum cells must carry the option value, not its label, and
  dates are passed through as cell text validated by the create DTO.
- `all_or_nothing` commits once through the service layer, so a failed row rolls
  the whole file back. `skip_invalid` keeps the rows that succeeded.
- Previews expire after `EXPORT_FILE_RETENTION_HOURS` (default 24); expired
  previews are rejected at commit and removed by the daily 04:40 cleanup.
