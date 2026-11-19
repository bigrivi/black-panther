import {
    CheckboxElement,
    PasswordElement,
    TextareaAutosizeElement,
    TextFieldElement,
} from "react-hook-form-mui";

import { BooleanField } from "@refinedev/mui";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

const text: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <TextFieldElement
            helperText={helperTextOf(field, renderHelp)}
            required={required}
            name={name}
            id={name}
        />
    ),
    defaultValue: () => "",
};

const textarea: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <TextareaAutosizeElement
            hiddenLabel
            required={required}
            maxRows={3}
            helperText={helperTextOf(field, renderHelp)}
            name={name}
            id={name}
        />
    ),
    defaultValue: () => "",
};

/** Passwords are never echoed back: the list column shows a placeholder. */
const password: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <PasswordElement
            helperText={helperTextOf(field, renderHelp)}
            required={required}
            fullWidth
            name={name}
            id={name}
        />
    ),
    defaultValue: () => "",
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: () => "********",
    }),
};

const number: FieldTypeDef = {
    // TextFieldElement already turns the input into a number for type="number".
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <TextFieldElement
            type="number"
            helperText={helperTextOf(field, renderHelp)}
            required={required}
            name={name}
            id={name}
        />
    ),
    Column: (_field, { base }) => ({
        ...base,
        filterVariant: "range",
        // The variant's default (betweenInclusive) has no CRUD operator.
        filterFn: "between",
        muiTableBodyCellProps: { align: "right" },
    }),
};

const checkbox: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <CheckboxElement
            helperText={helperTextOf(field, renderHelp)}
            required={required}
            name={name}
        />
    ),
    defaultValue: () => false,
    Column: (_field, { base }) => ({
        ...base,
        filterVariant: "checkbox",
        enableColumnFilterModes: false,
        Cell: ({ cell }) => <BooleanField value={cell.getValue()} />,
    }),
};

export const basicFieldTypes: Record<string, FieldTypeDef> = {
    text,
    textarea,
    password,
    number,
    checkbox,
};
