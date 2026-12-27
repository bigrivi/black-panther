import { FormProvider,useForm } from "react-hook-form";
import { describe, expect, it, vi } from "vitest";

import { UiField, UiSchema } from "@/interfaces";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import { LocalizationProvider } from "@mui/x-date-pickers/LocalizationProvider";
import { render, screen } from "@testing-library/react";

import { SchemaForm } from "../index";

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

vi.mock("@refinedev/core", () => ({
    useTranslate: () => (key: string, opts?: unknown) =>
        typeof opts === "string"
            ? opts
            : ((opts as { defaultValue?: string })?.defaultValue ?? key),
    useList: () => ({
        result: {
            data: [
                { id: 1, name: "Root", parent_id: null },
                { id: 2, name: "Child", parent_id: 1 },
            ],
            total: 2,
        },
        query: { refetch: () => undefined, isLoading: false },
    }),
}));

const field = (overrides: Partial<UiField>): UiField => ({
    name: "f",
    type: "text",
    label: "F",
    labelKey: "f",
    description: null,
    required: false,
    default: null,
    readOnly: false,
    exportable: true,
    searchable: false,
    sensitive: false,
    visibleWhen: null,
    hideInList: false,
    priority: 0,
    options: null,
    reference: null,
    searchKey: null,
    validation: {
        minLength: null,
        maxLength: null,
        pattern: null,
        min: null,
        max: null,
        matches: null,
    },
    item: null,
    ...overrides,
});

const Harness = ({
    fields,
    defaults,
}: {
    fields: UiField[];
    defaults: Record<string, unknown>;
}) => {
    const methods = useForm({ defaultValues: defaults });
    const schema: UiSchema = {
        version: 1,
        module: "probe",
        kind: "create",
        fields,
    } as UiSchema;
    return (
        <LocalizationProvider dateAdapter={AdapterDayjs}>
            <FormProvider {...methods}>
                <SchemaForm schema={schema} formContext={methods} />
            </FormProvider>
        </LocalizationProvider>
    );
};

describe("new field types", () => {
    it("renders slider, rate and color controls", () => {
        const { container } = render(
            <Harness
                defaults={{ s: 40, r: 3, c: "#ff0000" }}
                fields={[
                    field({
                        name: "s",
                        type: "slider",
                        validation: {
                            minLength: null,
                            maxLength: null,
                            pattern: null,
                            min: 0,
                            max: 100,
                            matches: null,
                        },
                    }),
                    field({ name: "r", type: "rate" }),
                    field({ name: "c", type: "color" }),
                ]}
            />
        );
        expect(screen.getByRole("slider")).toBeTruthy();
        expect(
            container.querySelectorAll('input[type="radio"]').length
        ).toBeGreaterThanOrEqual(5);
        expect(container.querySelector('input[type="color"]')).toBeTruthy();
    });

    it("renders time and date-range pickers", () => {
        const { container } = render(
            <Harness
                defaults={{ t: "09:30", d: ["2026-01-01", "2026-01-31"] }}
                fields={[
                    field({ name: "t", type: "time" }),
                    field({ name: "d", type: "daterange" }),
                ]}
            />
        );
        const inputs = [...container.querySelectorAll("input")].filter(
            (el) => el.value !== ""
        );
        expect(inputs.map((el) => el.value).join(" ")).toContain("09:30");
    });

    it("renders upload button and richtext toolbar", () => {
        render(
            <Harness
                defaults={{ a: null, bio: "" }}
                fields={[
                    field({ name: "a", type: "upload" }),
                    field({ name: "bio", type: "richtext" }),
                ]}
            />
        );
        expect(screen.getByRole("button", { name: "Upload" })).toBeTruthy();
        expect(screen.getByRole("button", { name: "Bold" })).toBeTruthy();
    });

    it("renders cascader levels from the reference tree", async () => {
        render(
            <Harness
                defaults={{ region: [1] }}
                fields={[field({ name: "region", type: "cascader", reference: "department" })]}
            />
        );
        expect(await screen.findByText("Root")).toBeTruthy();
        // The second level renders its select (options appear on open).
        expect(screen.getAllByRole("combobox").length).toBeGreaterThanOrEqual(2);
    });

    it("hides fields whose visibleWhen rule does not match", () => {
        render(
            <Harness
                defaults={{ kind: "a", detail: "" }}
                fields={[
                    field({ name: "kind", type: "text" }),
                    field({
                        name: "detail",
                        type: "text",
                        label: "Detail",
                        visibleWhen: { field: "kind", equals: "b" },
                    }),
                ]}
            />
        );
        expect(screen.queryByLabelText("Detail")).toBeNull();
    });
});
