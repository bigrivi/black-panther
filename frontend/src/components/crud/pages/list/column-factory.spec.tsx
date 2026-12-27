import { describe, expect, it, vi } from "vitest";

import { UiField } from "@/interfaces";

vi.mock("@refinedev/mui", () => ({
    BooleanField: ({ value }: { value?: unknown }) => (
        <span>{String(Boolean(value))}</span>
    ),
    RefineThemes: {
        Magenta: { components: {} },
        MagentaDark: { components: {} },
    },
    useAutocomplete: () => ({ autocompleteProps: { options: [] } }),
    DateField: ({ value }: { value?: unknown }) => (
        <span>{String(value ?? "")}</span>
    ),
}));

vi.mock("@/libs/axios", () => ({
    default: { get: vi.fn(), post: vi.fn() },
}));

import { columnDefFactory } from "./column-factory";

const t = ((key: string) => key) as never;

const field = (overrides: Partial<UiField>): UiField =>
    ({
        name: "custom_data.score",
        type: "number",
        label: "Score",
        labelKey: "toy.fields.custom_data.score",
        searchKey: "custom_data.score",
        ...overrides,
    }) as UiField;

describe("columnDefFactory custom fields", () => {
    it("enables filter and sort only when the definition opts in", () => {
        const open = columnDefFactory(
            field({ filterable: true, sortable: true }),
            t
        );
        expect(open.enableColumnFilter).toBe(true);
        expect(open.enableSorting).toBe(true);

        const closed = columnDefFactory(field({}), t);
        expect(closed.enableColumnFilter).toBe(false);
        expect(closed.enableSorting).toBe(false);
    });

    it("never enables sorting for array custom fields", () => {
        const column = columnDefFactory(
            field({
                name: "custom_data.tags",
                searchKey: "custom_data.tags",
                type: "multiSelect",
                filterable: true,
                sortable: true,
            }),
            t
        );
        expect(column.enableColumnFilter).toBe(true);
        expect(column.enableSorting).toBe(false);
    });

    it("keeps other dotted paths disabled", () => {
        const column = columnDefFactory(
            field({
                name: "details.note",
                searchKey: "details.note",
                type: "text",
                filterable: true,
                sortable: true,
            }),
            t
        );
        expect(column.enableColumnFilter).toBe(false);
        expect(column.enableSorting).toBe(false);
    });
});
