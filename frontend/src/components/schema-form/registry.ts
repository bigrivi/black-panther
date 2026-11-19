import type { MRT_ColumnDef } from "material-react-table";
import type { ComponentType } from "react";

import type { UiField } from "@/interfaces";

/** Props handed to every field type's form component. */
export interface FormFieldProps {
    field: UiField;
    name: string;
    required?: boolean;
    renderHelp?: boolean;
    /** Owning module, so per-module overrides can be applied. */
    module?: string;
}

/** Shared column skeleton, so a column factory only overrides what it needs. */
export interface ColumnCtx {
    base: MRT_ColumnDef<any>;
}

export interface FieldTypeDef {
    Form: ComponentType<FormFieldProps>;
    Column?: (field: UiField, ctx: ColumnCtx) => MRT_ColumnDef<any>;
    defaultValue?: (field: UiField) => unknown;
}

const registry = new Map<string, FieldTypeDef>();

/** Register (or replace) the renderer for a UI value type. */
export function registerFieldType(type: string, def: FieldTypeDef): void {
    registry.set(type, def);
}

export function getFieldType(type: string): FieldTypeDef | undefined {
    return registry.get(type);
}

/** Subset of Refine's translate function this module needs. */
export type Translate = (
    key: string,
    options?: { defaultValue?: string }
) => string;

/** Field label: the module's translation, falling back to the backend title. */
export const labelOf = (field: UiField, t: Translate) =>
    t(field.labelKey, { defaultValue: field.label });

/** Helper text shared by every form control. */
export const helperTextOf = (field: UiField, renderHelp?: boolean) =>
    renderHelp ? field.description ?? undefined : undefined;

/** Default value for a field: the declared default first, then the type's. */
export const defaultValueOf = (field: UiField) => {
    if (field.default !== undefined && field.default !== null) {
        return field.default;
    }
    return getFieldType(field.type ?? "")?.defaultValue?.(field) ?? null;
};
