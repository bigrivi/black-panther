import { FormProvider,useForm } from "react-hook-form";
import { describe, expect, it, vi } from "vitest";

import { UiField, UiSchema } from "@/interfaces";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import { LocalizationProvider } from "@mui/x-date-pickers/LocalizationProvider";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { SchemaForm } from "../index";

vi.mock("@refinedev/mui", () => ({
    BooleanField: ({ value }: { value?: unknown }) => (
        <span>{String(Boolean(value))}</span>
    ),
    RefineThemes: {
        Magenta: { components: {} },
        MagentaDark: { components: {} },
    },
    useAutocomplete: () => ({
        autocompleteProps: {
            options: [
                { id: 11, name: "Parent Dept" },
                { id: 12, name: "Child Dept" },
            ],
            loading: false,
        },
        onSearch: vi.fn(),
    }),
    DateField: ({ value }: { value?: unknown }) => (
        <span>{String(value ?? "")}</span>
    ),
}));

vi.mock("@/libs/axios", () => ({
    default: { get: vi.fn(), post: vi.fn() },
}));

vi.mock("@refinedev/core", () => ({
    useGetLocale: () => () => "en",
    useModal: () => ({ visible: false, show: vi.fn(), close: vi.fn() }),
    useTranslate: () => (key: string, opts?: unknown) =>
        typeof opts === "string"
            ? opts
            : ((opts as { defaultValue?: string })?.defaultValue ?? key),
    useList: () => ({
        result: {
            data: [
                {
                    id: 1,
                    name: "Root Dept",
                    parent_id: null,
                    children: [{ id: 2, name: "Child Dept", children: [] }],
                },
            ],
            total: 1,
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

const renderOne = (f: UiField, value: unknown = null) =>
    render(<Harness fields={[f]} defaults={{ [f.name]: value }} />);

describe("all form field types render a control", () => {
    it("text, textarea, password and number inputs", () => {
        const { container, rerender } = renderOne(field({ type: "text" }));
        expect(container.querySelector('input[name="f"]')).toBeTruthy();
        rerender(
            <Harness
                fields={[field({ type: "textarea" })]}
                defaults={{ f: "" }}
            />
        );
        expect(container.querySelector('textarea[name="f"]')).toBeTruthy();
        rerender(
            <Harness
                fields={[field({ type: "password" })]}
                defaults={{ f: "" }}
            />
        );
        expect(
            container.querySelector('input[name="f"][type="password"]')
        ).toBeTruthy();
        rerender(
            <Harness
                fields={[field({ type: "number" })]}
                defaults={{ f: 3 }}
            />
        );
        expect(
            container.querySelector('input[name="f"][type="number"]')
        ).toBeTruthy();
    });

    it("switch renders a checkbox input", () => {
        const { container } = renderOne(field({ type: "switch" }), true);
        expect(
            container.querySelector('input[type="checkbox"]')
        ).toBeTruthy();
    });

    it("checkbox renders a named checkbox input", () => {
        const { container } = renderOne(field({ type: "checkbox" }), true);
        expect(
            container.querySelector('input[type="checkbox"]')
        ).toBeTruthy();
    });

    it("select and multiSelect render comboboxes from options", () => {
        const options = [
            { label: "Alpha", value: "a" },
            { label: "Beta", value: "b" },
        ];
        const { rerender } = renderOne(field({ type: "select", options }));
        expect(screen.getByRole("combobox")).toBeTruthy();
        rerender(
            <Harness
                fields={[field({ type: "multiSelect", options })]}
                defaults={{ f: ["a"] }}
            />
        );
        expect(screen.getAllByRole("combobox").length).toBeGreaterThanOrEqual(1);
    });

    it("checkboxGroup renders toggle buttons per option", () => {
        renderOne(
            field({
                type: "checkboxGroup",
                options: [
                    { label: "Alpha", value: "a" },
                    { label: "Beta", value: "b" },
                ],
            }),
            []
        );
        expect(screen.getByText("Alpha")).toBeTruthy();
        expect(screen.getByText("Beta")).toBeTruthy();
    });

    it("date and datetime render pickers", () => {
        const { container, rerender } = renderOne(field({ type: "date" }));
        expect(container.querySelector("input")).toBeTruthy();
        rerender(
            <Harness
                fields={[field({ type: "datetime" })]}
                defaults={{ f: null }}
            />
        );
        expect(container.querySelector("input")).toBeTruthy();
    });

    it("reference and referenceArray render autocomplete comboboxes", () => {
        const { rerender } = renderOne(
            field({ type: "reference", reference: "department" })
        );
        expect(screen.getByRole("combobox")).toBeTruthy();
        rerender(
            <Harness
                fields={[
                    field({ type: "referenceArray", reference: "department" }),
                ]}
                defaults={{ f: [] }}
            />
        );
        expect(screen.getByRole("combobox")).toBeTruthy();
    });

    it("referenceNode renders the tree options", async () => {
        const { container } = renderOne(
            field({ type: "referenceNode", reference: "department" })
        );
        fireEvent.click(container.querySelector("input") as HTMLElement);
        expect(await screen.findByText("Root Dept")).toBeTruthy();
    });

    it("listTable renders the nested sub-form", () => {
        renderOne(
            field({
                type: "listTable",
                item: {
                    fields: [
                        field({ name: "title", label: "Title", type: "text" }),
                    ],
                },
            }),
            [{ title: "hello" }]
        );
        expect(screen.getByDisplayValue("hello")).toBeTruthy();
    });

    it("json flat dictionary uses key/value rows", () => {
        renderOne(field({ type: "json" }), { en: "Hello", zh: "你好" });
        expect(screen.getByDisplayValue("Hello")).toBeTruthy();
        expect(screen.getByDisplayValue("你好")).toBeTruthy();
    });

    it("json scalar uses a plain input", () => {
        renderOne(field({ type: "json" }), "red");
        expect(
            (screen.getByDisplayValue("red") as HTMLInputElement).tagName
        ).toBe("INPUT");
    });

    it("json scalar array uses a comma input", () => {
        renderOne(field({ type: "json" }), [1, 2]);
        expect(screen.getByDisplayValue("1, 2")).toBeTruthy();
    });

    it("json record array uses a table editor", async () => {
        renderOne(field({ type: "json" }), [
            { value: "a", label: { en: "A" } },
        ]);
        expect(await screen.findByDisplayValue("a")).toBeTruthy();
        expect(screen.getByDisplayValue("A")).toBeTruthy();
    });

    it("json nested values use the code editor", async () => {
        const { container } = renderOne(field({ type: "json" }), {
            deep: { nested: [1, { x: 2 }] },
        });
        await waitFor(
            () => expect(container.querySelector(".cm-editor")).toBeTruthy(),
            { timeout: 10000 }
        );
    });

});
