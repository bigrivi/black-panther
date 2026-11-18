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
};

export const listTableFieldTypes: Record<string, FieldTypeDef> = { listTable };
