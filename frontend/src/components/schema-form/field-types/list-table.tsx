import { ListTable } from "../list-table";
import { FieldTypeDef, FormFieldProps } from "../registry";

const listTable: FieldTypeDef = {
    Form: ({ field, name, required }: FormFieldProps) => (
        <ListTable
            required={required}
            description={field.description}
            name={name}
            fields={field.item?.fields ?? []}
        />
    ),
    defaultValue: () => [],
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        // Nested rows cannot render as a plain cell; show the row count.
        Cell: ({ cell }) => {
            const value = cell.getValue();
            return Array.isArray(value) ? String(value.length) : "-";
        },
    }),
};

export const listTableFieldTypes: Record<string, FieldTypeDef> = { listTable };
