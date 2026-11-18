---
name: add-value-type
description: End-to-end recipe for adding a new UI value_type to the dynamic module system (shared registry, backend Literal, form renderer, list column renderer, verification). Use whenever a field needs a new form control or table rendering that no existing value_type provides.
---

# Add a new value_type

A `value_type` is a metadata tag on backend SQLModel fields (`Field(value_type="...")`).
The backend serves the model's JSON schema (`app/modules/schema/api.py` -> `model_json_schema()`),
and the frontend dynamic pages turn each field's `value_type` into a form control and a table column.
The set of allowed names lives in one shared file consumed by both sides.

## 1. Registry (single source of truth)

- Append the new name to `shared/value-types.json` (repo root).
- Mirror it in `backend/app/common/value_types.py`:
  - add to the `ValueType` `Literal`,
  - add to `_FALLBACK`.
- Import-time drift check: `get_args(ValueType) != VALUE_TYPES` raises `RuntimeError`.
  If the backend fails to import after your change, the three lists diverged.

## 2. Frontend form renderer

Add cases in `frontend/src/components/schema-form/field-factory.tsx`:

- `renderBasic` switch — the normal (non-relation) rendering path;
  the `default` branch falls back to `TextFieldElement`.
- `renderReferenceChild` switch — the relation path (fields with `reference=`);
  unknown reference types render an error message, so a relation type needs an explicit case.

New controls come from `react-hook-form-mui` or `src/components/form/elements`.

## 3. Frontend list renderer

Add a case in `frontend/src/components/crud/pages/list/column-factory.tsx`
(`Cell` renderer + `filterVariant`). Fields without a matching case render as plain text columns.

## 4. Verify

1. Backend: `uv run test` in `backend/` — the smoke test imports the app,
   which triggers the registry drift check.
2. Frontend: `npm run build` in `frontend/` — type-checks the renderer cases.
3. Visual check: add the field to the toy model (`app/modules/toy/models.py`,
   `value_type="<new>"`), run both dev servers, open the dynamic list and create pages.

## Notes

- Renderer input metadata (`IFieldSchema` in `frontend/src/interfaces`): `name`,
  `valueType`, `title`, `description`, `options` (enum), `reference`, `search_key`,
  `priority`, `hide_in_list`, `schema` (for listTable children). Titles are used verbatim.
- Do not add a value_type for anything the `default` text fallback already renders well.
