import { CheckboxButtonGroup, SelectElement } from "react-hook-form-mui";

import {
    MultiSelectElement,
    ReferenceElement,
    SwitchElement,
} from "@/components/form/elements";
import { Box, Chip } from "@mui/material";
import { useTranslate } from "@refinedev/core";
import { BooleanField } from "@refinedev/mui";

import {
    FieldTypeDef,
    FormFieldProps,
    helperTextOf,
    labelOf,
} from "../registry";

const switchField: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <SwitchElement
            helperText={helperTextOf(field, renderHelp)}
            required={required}
            style={{ width: 50 }}
            label=""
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

const select: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => {
        if (field.reference) {
            // A select over a related module: the options are fetched, not declared.
            return (
                <ReferenceElement
                    name={name}
                    resource={field.reference}
                    required={required}
                >
                    <SelectElement
                        name={name}
                        helperText={helperTextOf(field, renderHelp)}
                        required={required}
                        fullWidth
                        labelKey="name"
                        valueKey="id"
                    />
                </ReferenceElement>
            );
        }
        return (
            <SelectElement
                name={name}
                helperText={helperTextOf(field, renderHelp)}
                required={required}
                fullWidth
                labelKey="label"
                valueKey="value"
                options={field.options ?? undefined}
            />
        );
    },
    Column: (field, { base }) => ({
        ...base,
        enableColumnFilterModes: false,
        filterSelectOptions: field.options?.map((item) => ({
            label: item.label,
            value: item.value + "",
        })),
        filterVariant: "select",
        filterFn: "equals",
        Cell: ({ cell }) =>
            field.options?.find((option) => option.value == cell.getValue())
                ?.label,
    }),
};

const chipListColumn: NonNullable<FieldTypeDef["Column"]> = (
    field,
    { base }
) => ({
    ...base,
    enableColumnFilterModes: false,
    filterSelectOptions: field.options?.map((item) => ({
        label: item.label,
        value: item.value + "",
    })),
    filterVariant: "multi-select",
    Cell: ({ cell }) => {
        const selected = (cell.getValue() as unknown[]) ?? [];
        return (
            <Box display="flex" flexWrap="wrap" gap="2px">
                {selected.map((value) => (
                    <Chip
                        key={String(value)}
                        size="small"
                        label={
                            field.options?.find(
                                (option) => option.value === value
                            )?.label ?? String(value)
                        }
                    />
                ))}
            </Box>
        );
    },
});

const multiSelect: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => {
        const t = useTranslate();
        return (
            <MultiSelectElement
                name={name}
                label={labelOf(field, t)}
                helperText={helperTextOf(field, renderHelp)}
                required={required}
                showChips
                options={field.options ?? []}
            />
        );
    },
    defaultValue: () => [],
    Column: chipListColumn,
};

const checkboxGroup: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <CheckboxButtonGroup
            name={name}
            helperText={helperTextOf(field, renderHelp)}
            required={required}
            options={field.options ?? []}
            labelKey="label"
            valueKey="value"
        />
    ),
    defaultValue: () => [],
    Column: chipListColumn,
};

export const choiceFieldTypes: Record<string, FieldTypeDef> = {
    switch: switchField,
    select,
    multiSelect,
    checkboxGroup,
};
