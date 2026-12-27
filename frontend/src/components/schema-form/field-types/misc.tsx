import { useController, useFormContext } from "react-hook-form";

import { Rating, Slider, Stack, TextField } from "@mui/material";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

const boundsOf = (field: FormFieldProps["field"]) => ({
    min: field.validation?.min ?? 0,
    max: field.validation?.max ?? 100,
});

const slider: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => {
        const { control } = useFormContext();
        const { field: controllerField } = useController({ name, control });
        const { min, max } = boundsOf(field);
        const value = Number(controllerField.value ?? min);
        return (
            <Stack direction="row" spacing={2} alignItems="center">
                <Slider
                    sx={{ flex: 1 }}
                    min={min}
                    max={max}
                    value={Number.isNaN(value) ? min : value}
                    onChange={(_, next) => controllerField.onChange(next)}
                    onBlur={controllerField.onBlur}
                    aria-label={field.name}
                />
                <TextField
                    size="small"
                    type="number"
                    required={required}
                    sx={{ width: 90 }}
                    value={Number.isNaN(value) ? "" : value}
                    onChange={(event) => {
                        const next = event.target.value;
                        controllerField.onChange(
                            next === "" ? null : Number(next)
                        );
                    }}
                    onBlur={controllerField.onBlur}
                    helperText={helperTextOf(field, renderHelp)}
                />
            </Stack>
        );
    },
    defaultValue: (field) => boundsOf(field).min,
};

const rate: FieldTypeDef = {
    Form: ({ field, name }: FormFieldProps) => {
        const { control } = useFormContext();
        const { field: controllerField } = useController({ name, control });
        const max = field.validation?.max ?? 5;
        return (
            <Stack spacing={0.5}>
                <Rating
                    name={name}
                    max={max}
                    value={Number(controllerField.value ?? 0)}
                    onChange={(_, next) =>
                        controllerField.onChange(next ?? 0)
                    }
                    onBlur={controllerField.onBlur}
                />
            </Stack>
        );
    },
    defaultValue: () => 0,
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => (
            <Rating
                readOnly
                size="small"
                value={Number(cell.getValue() ?? 0)}
            />
        ),
    }),
};

const HEX = /^#[0-9a-f]{6}$/i;

const color: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => {
        const { control } = useFormContext();
        const { field: controllerField } = useController({ name, control });
        const value = String(controllerField.value ?? "#000000");
        const pickerValue = HEX.test(value) ? value : "#000000";
        return (
            <Stack direction="row" spacing={1} alignItems="flex-start">
                <TextField
                    type="color"
                    size="small"
                    sx={{ width: 64 }}
                    value={pickerValue}
                    onChange={(event) =>
                        controllerField.onChange(event.target.value)
                    }
                    onBlur={controllerField.onBlur}
                    inputProps={{ "aria-label": field.name }}
                />
                <TextField
                    size="small"
                    fullWidth
                    required={required}
                    value={value}
                    onChange={(event) =>
                        controllerField.onChange(event.target.value)
                    }
                    onBlur={controllerField.onBlur}
                    helperText={helperTextOf(field, renderHelp)}
                    inputProps={{ placeholder: "#000000" }}
                />
            </Stack>
        );
    },
    defaultValue: () => "#000000",
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => {
            const value = String(cell.getValue() ?? "");
            if (!HEX.test(value)) {
                return "-";
            }
            return (
                <Stack direction="row" spacing={1} alignItems="center">
                    <span
                        style={{
                            width: 16,
                            height: 16,
                            borderRadius: 4,
                            backgroundColor: value,
                            border: "1px solid rgba(0,0,0,0.2)",
                            display: "inline-block",
                        }}
                    />
                    <span>{value}</span>
                </Stack>
            );
        },
    }),
};

export const miscFieldTypes: Record<string, FieldTypeDef> = {
    slider,
    rate,
    color,
};
