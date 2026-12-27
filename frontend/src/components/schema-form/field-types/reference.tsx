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
        Cell: ({ row }) => row.original[field.name]?.name,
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
        Cell: ({ row }) => row.original[field.name]?.name,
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
        Cell: ({ row }) => (
            <Box display="flex" flexWrap="wrap" gap="2px">
                {(row.original[field.name] ?? []).map(
                    (item: { id: number; name: string }) => (
                        <Chip size="small" key={item.id} label={item.name} />
                    )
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
