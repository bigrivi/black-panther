import { useController, useFormContext } from "react-hook-form";

import { MenuItem, Stack, TextField } from "@mui/material";
import { useList } from "@refinedev/core";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

type OptionRow = {
    id: number | string;
    parent_id?: number | string | null;
    [key: string]: unknown;
};

const optionLabel = (row: OptionRow): string =>
    String(row.name ?? row.title ?? row.label ?? row.id);

/** One cascade level: options filtered by the parent chosen above. */const LevelSelect = ({
    resource,
    parentId,
    value,
    onPick,
    placeholder,
}: {
    resource: string;
    parentId: number | string | null;
    value: number | string | null | undefined;
    onPick: (id: number | string) => void;
    placeholder: string;
}) => {
    const { result } = useList<OptionRow>({
        resource,
        pagination: { mode: "off" },
        filters:
            parentId === null
                ? []
                : [
                      {
                          field: "parent_id",
                          operator: "eq",
                          value: parentId,
                      },
                  ],
        queryOptions: { enabled: parentId !== "__skip__" },
    });
    const options = result?.data ?? [];
    if (parentId !== null && options.length === 0) {
        return null;
    }
    return (
        <TextField
            select
            size="small"
            fullWidth
            placeholder={placeholder}
            value={value ?? ""}
            onChange={(event) => onPick(event.target.value)}
        >
            {options.map((row) => (
                <MenuItem key={String(row.id)} value={String(row.id)}>
                    {optionLabel(row)}
                </MenuItem>
            ))}
        </TextField>
    );
};

/**
 * Cascading selects over a tree resource (`value_type=cascader` with
 * `reference`). The stored value is the id path, e.g. `[region, city, id]`,
 * so the field column should be JSON-typed on the backend.
 */
const CascaderForm = ({ field, name, renderHelp }: FormFieldProps) => {
    const { control } = useFormContext();
    const { field: controllerField } = useController({ name, control });
    const path = (
        Array.isArray(controllerField.value) ? controllerField.value : []
    ) as (number | string)[];
    const resource = field.reference ?? "";

    const pick = (level: number, id: number | string) => {
        const next = [...path.slice(0, level), id];
        controllerField.onChange(next);
    };

    // One extra level for the children of the deepest current selection;
    // it renders nothing when that node is a leaf.
    const levels = path.length + 1;
    return (
        <Stack spacing={1}>
            {Array.from({ length: levels }, (_, level) => (
                <LevelSelect
                    key={`${resource}-${level}-${path[level - 1] ?? "root"}`}
                    resource={resource}
                    parentId={level === 0 ? null : (path[level - 1] ?? null)}
                    value={path[level] ?? null}
                    onPick={(id) => pick(level, id)}
                    placeholder={field.label}
                />
            ))}
            {path.length > 0 && (
                <span style={{ fontSize: 12 }}>{helperTextOf(field, renderHelp)}</span>
            )}
        </Stack>
    );
};

const cascader: FieldTypeDef = {
    Form: CascaderForm,
    defaultValue: () => [],
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => {
            const value = cell.getValue();
            return Array.isArray(value) ? value.join(" / ") : "-";
        },
    }),
};

export const cascaderFieldTypes: Record<string, FieldTypeDef> = {
    cascader,
};
