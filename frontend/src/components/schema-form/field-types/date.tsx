import dayjs from "dayjs";

import { DatePickerField } from "@/components/form/elements";
import { defaultDataTimeFormat } from "@/constants";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

const date: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <DatePickerField
            name={name}
            required={required}
            helperText={helperTextOf(field, renderHelp)}
            format="YYYY-MM-DD"
        />
    ),
    Column: (field, { base }) => ({
        ...base,
        accessorFn: (row) =>
            row[field.name] ? new Date(row[field.name]) : null,
        filterVariant: "date-range",
        filterFn: "between",
        Cell: ({ row }) =>
            row.original[field.name]
                ? dayjs(row.original[field.name]).format("YYYY-MM-DD")
                : "",
    }),
};

const datetime: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <DatePickerField
            name={name}
            required={required}
            helperText={helperTextOf(field, renderHelp)}
            withTime
            format={defaultDataTimeFormat}
        />
    ),
    Column: (field, { base }) => ({
        ...base,
        accessorFn: (row) =>
            row[field.name] ? new Date(row[field.name]) : null,
        filterVariant: "datetime-range",
        filterFn: "between",
        Cell: ({ row }) =>
            row.original[field.name]
                ? dayjs(row.original[field.name]).format(defaultDataTimeFormat)
                : "",
    }),
};

export const dateFieldTypes: Record<string, FieldTypeDef> = {
    date,
    datetime,
};
