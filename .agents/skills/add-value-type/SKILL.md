---
name: add-value-type
description: End-to-end recipe for adding a new UI value_type to the dynamic module system (shared registry, backend Literal, form renderer, list column renderer, verification). Use whenever a field needs a new form control or table rendering that no existing value_type provides.
---

# Add a new value_type

A `value_type` is a metadata tag on backend SQLModel fields
(`Field(value_type=ValueType.text)`), taken from the `ValueType` enum in
`backend/app/common/value_types.py`. Plain strings still work, but the enum makes a
typo fail at import time.
The backend serves the model's JSON schema (`app/modules/schema/api.py` -> `model_json_schema()`),
and the frontend dynamic pages turn each field's `value_type` into a form control and a table column.
The set of allowed names lives in one shared file consumed by both sides.

## 1. Registry (single source of truth)

- Append the new name to `shared/value-types.json` (repo root).
- Mirror it in `backend/app/common/value_types.py`:
  - add a member to the `ValueType` `StrEnum`,
  - add it to `_FALLBACK`.
- Import-time drift check: the enum members are compared with
  `shared/value-types.json` and raise `RuntimeError` on mismatch.
  If the backend fails to import after your change, the three lists diverged.

## 2. Frontend renderer

Field types are registered, not switched on. Add a module under
`frontend/src/components/schema-form/field-types/` exporting a
`Record<string, FieldTypeDef>` and spread it in `field-types/index.ts`:

```ts
export const myFieldTypes: Record<string, FieldTypeDef> = {
    "<name>": {
        Form: ({ field, name, required, renderHelp }) => /* form control */,
        Column: (field, { base }) => ({ ...base, /* Cell, filterVariant */ }),
        defaultValue: () => null,
    },
};
```

`Form` is the only required part; an omitted `Column` renders a plain text column.
`fieldFactory` and `columnDefFactory` only look the type up, so no core file changes.
Controls come from `react-hook-form-mui` or `src/components/form/elements`.

## 3. Verify

1. Backend: `uv run test` in `backend/` — the smoke test imports the app,
   which triggers the registry drift check.
2. Frontend: `npm run build` in `frontend/` — type-checks the renderer cases.
3. Visual check: add the field to the toy model (`app/modules/toy/models.py`,
   `value_type=ValueType.<new>`), run both dev servers, open the dynamic list and
   create pages.

## Notes

- Renderer input metadata (`IFieldSchema` in `frontend/src/interfaces`): `name`,
  `valueType`, `title`, `description`, `options` (enum), `reference`, `search_key`,
  `priority`, `hide_in_list`, `schema` (for listTable children). Titles are used verbatim.
- Do not add a value_type for anything the `default` text fallback already renders well.
