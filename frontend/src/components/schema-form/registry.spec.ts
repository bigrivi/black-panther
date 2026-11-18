import { describe, expect, it } from "vitest";
import type { UiField } from "@/interfaces";
import { defaultValueOf, getFieldType, registerFieldType } from "./registry";

const field = (overrides: Partial<UiField>): UiField => ({
    name: "sample",
    type: "text",
    label: "Sample",
    labelKey: "toy.fields.sample",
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

describe("field type registry", () => {
    it("returns undefined for an unknown type", () => {
        expect(getFieldType("doesNotExist")).toBeUndefined();
    });

    it("registers a type and allows replacing it", () => {
        const Form = () => null;
        registerFieldType("custom", { Form });
        expect(getFieldType("custom")?.Form).toBe(Form);

        const Replacement = () => null;
        registerFieldType("custom", { Form: Replacement });
        expect(getFieldType("custom")?.Form).toBe(Replacement);
    });

    it("prefers the declared default over the type default", () => {
        registerFieldType("withDefault", {
            Form: () => null,
            defaultValue: () => "fallback",
        });

        expect(defaultValueOf(field({ type: "withDefault" }))).toBe("fallback");
        expect(
            defaultValueOf(field({ type: "withDefault", default: "declared" }))
        ).toBe("declared");
    });

    it("falls back to null when the type has no default", () => {
        expect(defaultValueOf(field({ type: "doesNotExist" }))).toBeNull();
    });
});
