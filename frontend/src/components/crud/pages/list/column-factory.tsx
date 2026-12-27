import { MRT_ColumnDef } from "material-react-table";

import {
    getFieldType,
    labelOf,
    Translate,
} from "@/components/schema-form/registry";
import { UiField } from "@/interfaces";

import "@/components/schema-form/field-types";

/** Build a list column for a field, delegating the type-specific parts. */
export const columnDefFactory = (
    field: UiField,
    t: Translate
): MRT_ColumnDef<any> => {
    const base: MRT_ColumnDef<any> = {
        accessorKey: field.searchKey ?? field.name,
        header: labelOf(field, t),
        size: 200,
        // Runtime custom fields (custom_data.<key>) cannot be filtered or
        // sorted through the generic query denylist yet.
        ...(field.name.includes(".")
            ? { enableColumnFilter: false, enableSorting: false }
            : {}),
    };
    const def = getFieldType(field.type ?? "");
    return def?.Column?.(field, { base }) ?? base;
};
