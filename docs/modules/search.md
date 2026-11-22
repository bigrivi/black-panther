# Global search and command palette (P5-9)

Database-level search (`LIKE`) over fields marked `searchable=True`; no search
engine.

## Backend

- `Field(..., searchable=True)` is emitted as `searchable` in the UI schema.
- `GET /api/search?q=&limit=` (authenticated, rate limit 20/min/IP):
  - `q` ≥ 2; `%`, `_` and `\` are escaped and matched literally.
  - Only modules the caller may `{module}:list` and that declare searchable
    fields are queried, at most `SEARCH_MAX_MODULES` (default 8).
  - Each module is limited to 5 rows and 1.5 s; a timeout sets `partial: true`.
  - Results: `{module, id, title, subtitle, link}`. `title` uses
    `__display_field__`, `link` uses `__search_link__` (default
    `/{module}/edit/{id}`).
  - The query text is never logged.
- `Parameter.name/key` are marked searchable as the working example.

## Frontend

- `registerCommand({id, title, keywords?, visible?, perform})` in
  `extension-points`; `getCommands()` for the palette.
- `CommandPalette` (header, `Cmd/Ctrl+K`): pages (menu labels, fuzzy filter),
  record results (debounced 200 ms + `AbortController`) and actions (registered
  commands plus theme toggle, language toggle, sign out and "New <module>" when
  the identity carries `{module}:create`). ↑/↓/Enter/Esc, plain text.

## Known limits

- Data scope is applied: `build_query` reads the request context even though the
  search uses its own session, so `scope_condition()` still applies in HTTP.
- Custom fields are searched only when the definition has `searchable` set,
  the caller's roles pass `visible_keys(..., "read")` and the entity exposes
  `custom_data`. MySQL/MariaDB and PostgreSQL use the portable
  `custom_data[key].as_string()` expression.
- Subtitle uses the next two searchable field values.
- Modules beyond `SEARCH_MAX_MODULES` are not searched; matching is a plain
  substring (`LIKE`), so the palette does not highlight partial matches.
