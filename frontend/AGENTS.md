# Frontend AGENTS.md

Rules for React + Refine + MUI frontend work (`frontend/`).

## Layout

```ini
src/index.tsx / App.tsx   # entry, Refine root
src/resources.tsx         # resource registry (Refine resources → sidebar/menu)
src/pages/                # page components, one folder per resource
src/providers/            # data-provider (REST adapter), auth-provider
src/components/           # shared components
src/i18n.ts + src/locales/{zh,en}.json   # i18next translations (bundled)
src/constants/value-types.ts  # value_type → form/table renderer mapping
src/theme.ts              # dark/light theme
```

## Rules

- Follow existing Refine patterns: data fetching goes through `useList`/`useOne`/`useForm` with the data-provider — never raw `fetch`/`axios` in pages.
- Tables use Material React Table; forms use `react-hook-form-mui`.
- The dynamic-module pages are rendered from backend field metadata (`value_type`, `reference`, `priority`, `hide_in_list`); to add a new value_type follow `.agents/skills/add-value-type/SKILL.md` — the registry lives in `shared/value-types.json` (imported by both backend and frontend via `src/constants/value-types.ts`), renderers are registered per type under `src/components/schema-form/field-types/` and looked up by `schema-form/field-factory.tsx` and `crud/pages/list/column-factory.tsx`.
- User-visible text goes through i18next keys; add translations to both `src/locales/zh.json` and `src/locales/en.json`.
- Formatting: Prettier (`.prettierrc`); run `npm run build` (or lint if configured) before finishing a task.
