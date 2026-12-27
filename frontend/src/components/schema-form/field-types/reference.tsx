import { ReferenceFilter, ReferenceNodeFilter } from "@/components/filter";
import {
    AutocompleteArrayElement,
    AutocompleteElement,
    ReferenceArrayElement,
    ReferenceElement,
    ReferenceNodeElement,
    TreeSelectFieldElement,
} from "@/components/form/elements";
import { Box, Chip } from "@mui/material";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

const reference: FieldTypeDef = {
    Form: ({ field, name, required }: FormFieldProps) => (
        <ReferenceElement
            name={name}
            resource={field.reference!}
            required={required}
        >
            <AutocompleteElement required={required} />
        </ReferenceElement>
    ),
    Column: (field, { base }) => ({
        ...base,
        enableColumnFilterModes: false,
        filterFn: "equals",
        Filter: ({ header }) => (
            <ReferenceFilter header={header} resource={field.reference!} />
        ),
        Cell: ({ cell }) => {
            const value = cell.getValue() as
                | { name?: string }
                | number
                | string
                | null
                | undefined;
            if (value && typeof value === "object") {
                return value.name ?? "";
            }
            return value ?? "";
        },
    }),
};

const referenceNode: FieldTypeDef = {
    Form: ({ field, name, required, renderHelp }: FormFieldProps) => (
        <ReferenceNodeElement
            name={name}
            resource={field.reference!}
            required={required}
        >
            <TreeSelectFieldElement
                helperText={helperTextOf(field, renderHelp)}
                required={required}
            />
        </ReferenceNodeElement>
    ),
    Column: (field, { base }) => ({
        ...base,
        enableColumnFilterModes: false,
        filterFn: "equals",
        Filter: ({ header }) => (
            <ReferenceNodeFilter header={header} resource={field.reference!} />
        ),
        Cell: ({ cell }) => {
            const value = cell.getValue() as
                | { name?: string }
                | number
                | string
                | null
                | undefined;
            if (value && typeof value === "object") {
                return value.name ?? "";
            }
            return value ?? "";
        },
    }),
};

const referenceArray: FieldTypeDef = {
    Form: ({ field, name, required }: FormFieldProps) => (
        <ReferenceArrayElement
            name={name}
            resource={field.reference!}
            required={required}
        >
            <AutocompleteArrayElement required={required} />
        </ReferenceArrayElement>
    ),
    defaultValue: () => [],
    Column: (field, { base }) => ({
        ...base,
        enableColumnFilterModes: false,
        filterFn: "any",
        enableSorting: false,
        Filter: ({ header }) => (
            <ReferenceFilter header={header} resource={field.reference!} />
        ),
        Cell: ({ cell }) => (
            <Box display="flex" flexWrap="wrap" gap="2px">
                {((cell.getValue() as unknown[] | null) ?? []).map(
                    (item, index) => {
                        const isObject =
                            typeof item === "object" && item !== null;
                        const key = isObject
                            ? String((item as { id: number }).id)
                            : String(item);
                        const label = isObject
                            ? ((item as { name?: string }).name ?? key)
                            : String(item);
                        return (
                            <Chip
                                size="small"
                                key={`${key}-${index}`}
                                label={label}
                            />
                        );
                    }
                )}
            </Box>
        ),
    }),
};

export const referenceFieldTypes: Record<string, FieldTypeDef> = {
    reference,
    referenceNode,
    referenceArray,
};
