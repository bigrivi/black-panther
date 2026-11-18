import { UiField } from "@/interfaces";
import { MRT_ColumnDef } from "material-react-table";
import { getFieldType } from "@/components/schema-form/registry";
import "@/components/schema-form/field-types";

/** Build a list column for a field, delegating the type-specific parts. */
export const columnDefFactory = (field: UiField): MRT_ColumnDef<any> => {
    const base: MRT_ColumnDef<any> = {
        accessorKey: field.searchKey ?? field.name,
        header: field.label,
        size: 200,
    };
    const def = getFieldType(field.type ?? "");
    return def?.Column?.(field, { base }) ?? base;
};
