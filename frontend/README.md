# BlackPanther - Frontend

The frontend is built with [Vite](https://vitejs.dev/), [React](https://reactjs.org/), [TypeScript](https://www.typescriptlang.org/), [Refine dev](https://refine.dev/), [Material React Table](https://www.material-react-table.com/) and [Material UI](https://material-ui.com/).

The project is built using a refine framework that fully adheres to their development guidelines,Then implement your own set of DataProvider, for more details, please refer to [Refine dev](https://refine.dev/docs/packages/cli/)

## Getting Started

1. Install dependencies

```bash
# If using npm
npm install

# If using yarn
yarn install
```

2. Change the VITE_API_URL variable in the .env file to point to your backend server address

## Available Scripts

### Running the development server.

```bash
yarn dev
```

### Building for production.

```bash
yarn build
```

### Running the production server.

```bash
yarn start
```

## Custom field types

The dynamic module pages render each backend field through a registry keyed by its
`value_type`. A field type is one object with three optional parts:

```ts
import { registerFieldType } from "@/components/schema-form/field-types";
import { TextFieldElement } from "react-hook-form-mui";

registerFieldType("rating", {
    // The form control. `name` is the react-hook-form path (dots for nested rows).
    Form: ({ field, name, required, renderHelp }) => (
        <TextFieldElement
            name={name}
            type="number"
            required={required}
            helperText={renderHelp ? field.description : undefined}
        />
    ),
    // Optional: list column. `base` already carries accessorKey/header/size.
    Column: (_field, { base }) => ({ ...base, filterVariant: "range" }),
    // Optional: value used when the field declares no default.
    defaultValue: () => null,
});
```

`FieldTypeDef` is `{ Form, Column?, defaultValue? }`; `Column` and `defaultValue`
may be omitted, and an omitted `Column` renders a plain text column.

Import the side-effect module once before rendering (the dynamic pages already do):
`import "@/components/schema-form/field-types"` registers all built-in types.

An unregistered type is loud in development: the form shows an
`Unregistered field type: <name>` placeholder and logs a `console.error`. In a
production build it degrades to a plain text input, so a missing registration
never blocks saving a record.

To make the type usable from the backend, add its name to
`shared/value-types.json` as well; see `.agents/skills/add-value-type/SKILL.md`.

## Customising a dynamic module

The generated `/:resource` pages cover the common case. When one module needs more,
register an override in `src/overrides/index.tsx` (imported once from `src/index.tsx`):

```tsx
import { registerModuleOverride } from "@/components/crud/overrides";

registerModuleOverride("toy", {
    // Patch one field: any FieldTypeDef part, plus `hidden`.
    fields: {
        text1: {
            Form: ({ name, required }) => (
                <TextFieldElement name={name} required={required} fullWidth />
            ),
        },
        secret: { hidden: true },
    },
    // Post-process one generated list column.
    columns: {
        text2: (base) => ({
            ...base,
            Cell: ({ cell }) => <b>{cell.getValue()}</b>,
        }),
    },
    // Or replace a whole page; the generated one is not rendered at all.
    // List: MyToyList,
});
```

`fields[name]` merges over the registered `FieldTypeDef`; a patch without `Form`
keeps the registered control, and `hidden: true` drops the field from forms and
lists. `columns[name]` receives the generated column and returns the replacement.
Deleting the registration restores the default behaviour.

## License

MIT
