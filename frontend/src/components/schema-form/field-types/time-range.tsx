import dayjs from "dayjs";
import { useController, useFormContext } from "react-hook-form";

import { Stack } from "@mui/material";
import { DatePicker, TimePicker } from "@mui/x-date-pickers";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

const time: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => {
        const { control } = useFormContext();
        const { field: controllerField, fieldState } = useController({
            name,
            control,
        });
        const raw = controllerField.value as string | null | undefined;
        return (
            <TimePicker
                value={raw ? dayjs(`2020-01-01T${raw}`) : null}
                onChange={(next) =>
                    controllerField.onChange(
                        next ? next.format("HH:mm") : null
                    )
                }
                onClose={() => controllerField.onBlur()}
                format="HH:mm"
                slotProps={{
                    textField: {
                        id: name,
                        required,
                        fullWidth: true,
                        error: !!fieldState.error,
                        helperText:
                            fieldState.error?.message ??
                            helperTextOf(field, renderHelp),
                        onBlur: () => controllerField.onBlur(),
                    },
                }}
            />
        );
    },
    defaultValue: () => null,
};

const daterange: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => {
        const { control } = useFormContext();
        const { field: controllerField, fieldState } = useController({
            name,
            control,
        });
        const pair = (Array.isArray(controllerField.value)
            ? controllerField.value
            : []) as (string | null)[];
        const setPart = (index: number, next: string | null) => {
            const updated = [...pair];
            updated[index] = next;
            controllerField.onChange(
                updated.some((v) => v !== null && v !== undefined)
                    ? updated
                    : null
            );
        };
        return (
            <Stack direction="row" spacing={1}>
                {(["start", "end"] as const).map((part, index) => (
                    <DatePicker
                        key={part}
                        value={pair[index] ? dayjs(pair[index] as string) : null}
                        onChange={(next) =>
                            setPart(
                                index,
                                next ? next.format("YYYY-MM-DD") : null
                            )
                        }
                        onClose={() => controllerField.onBlur()}
                        format="YYYY-MM-DD"
                        slotProps={{
                            textField: {
                                id: index === 0 ? name : `${name}-end`,
                                required: required && index === 0,
                                fullWidth: true,
                                error: !!fieldState.error,
                                helperText:
                                    index === 0
                                        ? (fieldState.error?.message ??
                                          helperTextOf(field, renderHelp))
                                        : undefined,
                                onBlur: () => controllerField.onBlur(),
                            },
                        }}
                    />
                ))}
            </Stack>
        );
    },
    defaultValue: () => null,
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => {
            const value = cell.getValue();
            if (!Array.isArray(value)) {
                return "-";
            }
            const [start, end] = value;
            return `${start ?? "…"} ~ ${end ?? "…"}`;
        },
    }),
};

export const timeRangeFieldTypes: Record<string, FieldTypeDef> = {
    time,
    daterange,
};
