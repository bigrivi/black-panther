import { MRT_ColumnDef } from "material-react-table";

import {
    getFieldType,
    labelOf,
    Translate,
} from "@/components/schema-form/registry";
import { UiField } from "@/interfaces";

import "@/components/schema-form/field-types";

/** Runtime custom fields whose JSON arrays have no meaningful sort order. */
const CUSTOM_ARRAY_TYPES = new Set([
    "multiSelect",
    "referenceArray",
    "cascader",
    "daterange",
]);

/** Build a list column for a field, delegating the type-specific parts. */
export const columnDefFactory = (
    field: UiField,
    t: Translate
): MRT_ColumnDef<any> => {
    const isCustomField = field.name.startsWith("custom_data.");
    const base: MRT_ColumnDef<any> = {
        accessorKey: field.searchKey ?? field.name,
        header: labelOf(field, t),
        size: 200,
        // Custom fields are filterable/sortable only when the definition
        // opts in (and the backend re-checks the caller's role visibility);
        // other dotted paths stay server-unqueryable and disabled.
        ...(isCustomField
            ? {
                  enableColumnFilter: !!field.filterable,
                  enableSorting:
                      !!field.sortable &&
                      !CUSTOM_ARRAY_TYPES.has(field.type ?? ""),
              }
            : field.name.includes(".")
              ? { enableColumnFilter: false, enableSorting: false }
              : {}),
    };
    const def = getFieldType(field.type ?? "");
    return def?.Column?.(field, { base }) ?? base;
};
