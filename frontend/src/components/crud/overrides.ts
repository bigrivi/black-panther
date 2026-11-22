import { ComponentType } from "react";
import { MRT_ColumnDef } from "material-react-table";

import { FieldTypeDef, getFieldType } from "@/components/schema-form/registry";
import { UiField } from "@/interfaces";

/**
 * Per-module escape hatch for the generated pages.
 *
 * A whole-page component wins outright; otherwise `fields` and `columns` patch
 * the generated ones by field name.
 */
export interface ModuleOverride {
    List?: ComponentType;
    Create?: ComponentType;
    Edit?: ComponentType;
    fields?: Record<string, Partial<FieldTypeDef> & { hidden?: boolean }>;
    columns?: Record<string, (base: MRT_ColumnDef<any>) => MRT_ColumnDef<any>>;
    /** Opt out of the extension points for this module's pages. */
    extensions?: { toolbar?: false; panels?: false };
}

const overrides = new Map<string, ModuleOverride>();

export function registerModuleOverride(
    module: string,
    override: ModuleOverride
): void {
    overrides.set(module, override);
}

export function getModuleOverride(
    module: string | undefined
): ModuleOverride | undefined {
    return module ? overrides.get(module) : undefined;
}

/** Field type for a module, with the module's own overrides merged in. */
export function fieldTypeFor(
    module: string | undefined,
    field: UiField
): FieldTypeDef | undefined {
    const base = getFieldType(field.type ?? "");
    const override = getModuleOverride(module)?.fields?.[field.name];
    if (!override) {
        return base;
    }
    const { hidden: _hidden, ...patch } = override;
    // A patch without a Form cannot render, so keep the registered type then.
    return patch.Form ? ({ ...base, ...patch } as FieldTypeDef) : base;
}

/** Whether the module hides this field from its forms and list. */
export function isFieldHidden(
    module: string | undefined,
    name: string
): boolean {
    return !!getModuleOverride(module)?.fields?.[name]?.hidden;
}

/** Apply the module's column override for a field, if it declares one. */
export function applyColumnOverride(
    module: string | undefined,
    name: string,
    column: MRT_ColumnDef<any>
): MRT_ColumnDef<any> {
    return getModuleOverride(module)?.columns?.[name]?.(column) ?? column;
}
