import type { MRT_ColumnDef } from "material-react-table";
import { describe, expect, it } from "vitest";

import { registerFieldType } from "@/components/schema-form/registry";
import type { UiField } from "@/interfaces";

import {
    applyColumnOverride,
    fieldTypeFor,
    getModuleOverride,
    isFieldHidden,
    registerModuleOverride,
} from "./overrides";

const field = (overrides: Partial<UiField> = {}): UiField => ({
    name: "sample",
    type: "text",
    label: "Sample",
    labelKey: "sample.fields.sample",
    required: false,
    readOnly: false,
    hideInList: false,
    priority: 0,
    validation: {
        minLength: null,
        maxLength: null,
        pattern: null,
        min: null,
        max: null,
    },
    ...overrides,
});

describe("module overrides", () => {
    it("returns undefined for a module without overrides", () => {
        expect(getModuleOverride("unknown")).toBeUndefined();
    });

    it("keeps the registered type when a field patch has no Form", () => {
        const Form = () => null;
        registerFieldType("text", { Form });
        registerModuleOverride("patchOnly", { fields: { sample: {} } });

        expect(fieldTypeFor("patchOnly", field())?.Form).toBe(Form);
    });

    it("replaces the form control when a patch provides one", () => {
        registerFieldType("text", { Form: () => null });
        const Custom = () => null;
        registerModuleOverride("withForm", {
            fields: { sample: { Form: Custom } },
        });

        expect(fieldTypeFor("withForm", field())?.Form).toBe(Custom);
        expect(fieldTypeFor("otherModule", field())?.Form).not.toBe(Custom);
    });

    it("hides only the fields the module marks hidden", () => {
        registerModuleOverride("hidden", {
            fields: { sample: { hidden: true } },
        });

        expect(isFieldHidden("hidden", "sample")).toBe(true);
        expect(isFieldHidden("hidden", "other")).toBe(false);
        expect(isFieldHidden(undefined, "sample")).toBe(false);
    });

    it("wraps a column with the module override, or returns it untouched", () => {
        const base: MRT_ColumnDef<any> = { accessorKey: "sample", header: "" };
        const Cell = () => null;
        registerModuleOverride("columns", {
            columns: { sample: (column) => ({ ...column, Cell }) },
        });

        expect(applyColumnOverride("columns", "sample", base).Cell).toBe(Cell);
        expect(applyColumnOverride("columns", "other", base)).toBe(base);
    });
});
