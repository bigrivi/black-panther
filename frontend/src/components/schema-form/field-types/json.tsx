import { useState } from "react";
import { useController, useFormContext } from "react-hook-form";

import { TextField } from "@mui/material";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

const stringify = (value: unknown): string => {
    if (value === null || value === undefined) {
        return "";
    }
    return typeof value === "string" ? value : JSON.stringify(value, null, 2);
};

/** JSON documents edited as text; invalid JSON is reported, never submitted. */
const JsonForm = ({ field, name, required, renderHelp }: FormFieldProps) => {
    const { control, setError, clearErrors } = useFormContext();
    const { field: controllerField } = useController({ name, control });
    const [text, setText] = useState(() => stringify(controllerField.value));
    const [invalid, setInvalid] = useState(false);

    const onChange = (event: React.ChangeEvent<HTMLInputElement>) => {
        const value = event.target.value;
        setText(value);
        if (!value.trim()) {
            controllerField.onChange(null);
            setInvalid(false);
            clearErrors(name);
            return;
        }
        try {
            controllerField.onChange(JSON.parse(value));
            setInvalid(false);
            clearErrors(name);
        } catch {
            setInvalid(true);
            setError(name, { type: "validate", message: "Invalid JSON" });
        }
    };

    return (
        <TextField
            id={name}
            name={name}
            fullWidth
            multiline
            minRows={1}
            maxRows={6}
            required={required}
            value={text}
            onChange={onChange}
            onBlur={controllerField.onBlur}
            error={invalid}
            helperText={
                invalid ? "Invalid JSON" : helperTextOf(field, renderHelp)
            }
        />
    );
};

const json: FieldTypeDef = {
    Form: JsonForm,
    defaultValue: () => null,
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => {
            const value = cell.getValue();
            if (value === null || value === undefined) {
                return "-";
            }
            const text = JSON.stringify(value);
            return text.length > 80 ? `${text.slice(0, 80)}…` : text;
        },
    }),
};

export const jsonFieldTypes: Record<string, FieldTypeDef> = {
    json,
};
