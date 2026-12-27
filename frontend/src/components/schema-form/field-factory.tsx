import { TextFieldElement } from "react-hook-form-mui";

import { Box, Typography } from "@mui/material";

import { fieldTypeFor } from "../crud/overrides";

import { FormFieldProps, helperTextOf } from "./registry";

import "./field-types";

const MissingType = ({ type }: { type: string }) => (
    <Box
        sx={{
            border: "1px dashed",
            borderColor: "error.main",
            borderRadius: 1,
            p: 1,
        }}
    >
        <Typography color="error" variant="body2">
            Unregistered field type: {type}
        </Typography>
    </Box>
);

/**
 * Render the form control for a field, looking its type up in the registry.
 *
 * An unregistered type is loud in development and degrades to a plain text
 * input in production, so a missing registration never blocks a save.
 */
export const fieldFactory = ({
    field,
    name,
    required,
    renderHelp = true,
    module,
}: FormFieldProps) => {
    const def = fieldTypeFor(module, field);
    if (!def) {
        if (import.meta.env.DEV) {
            console.error(
                `No renderer registered for field type "${field.type}" (field "${field.name}"). ` +
                    "Call registerFieldType() to add one."
            );
            return <MissingType type={field.type ?? "null"} />;
        }
        return (
            <TextFieldElement
                helperText={helperTextOf(field, renderHelp)}
                required={required}
                name={name}
                id={name}
            />
        );
    }

    const Form = def.Form;
    return (
        <Form
            field={field}
            name={name}
            required={required}
            renderHelp={renderHelp}
        />
    );
};
