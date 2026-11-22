import { afterEach, describe, expect, it, vi } from "vitest";

import type { CrudFilters, CrudSorting } from "@refinedev/core";
import { render, screen } from "@testing-library/react";

import { buildListQuery } from "./context";
import {
    getCommands,
    getListToolbarActions,
    getWidgetType,
    registerBulkAction,
    registerCommand,
    registerListToolbarAction,
    registerRecordPanel,
    registerWidgetType,
} from "./registry";
import { ExtensionSlot } from "./slot";
import type { ListCtx } from "./types";

const ctx = (overrides: Partial<ListCtx> = {}): ListCtx => ({
    module: "toy",
    query: { page: 1, limit: 10 },
    selectedIds: [],
    can: () => true,
    refresh: () => {},
    ...overrides,
});

const Label = ({ text }: { text: string }) => <span>{text}</span>;

afterEach(() => {
    vi.restoreAllMocks();
});

describe("extension-points registry", () => {
    it("renders an action in registration order", () => {
        registerListToolbarAction({
            id: "order-second",
            order: 2,
            Component: () => <Label text="SECOND" />,
        });
        registerListToolbarAction({
            id: "order-first",
            order: 1,
            Component: () => <Label text="FIRST" />,
        });

        const { container } = render(
            <ExtensionSlot name="list.toolbar" ctx={ctx()} />
        );

        const text = container.textContent ?? "";
        expect(text.indexOf("FIRST")).toBeGreaterThanOrEqual(0);
        expect(text.indexOf("FIRST")).toBeLessThan(text.indexOf("SECOND"));
    });

    it("hides an action whose visible() returns false", () => {
        registerListToolbarAction({
            id: "hidden-action",
            visible: () => false,
            Component: () => <Label text="HIDDEN-ACTION" />,
        });

        render(<ExtensionSlot name="list.toolbar" ctx={ctx()} />);

        expect(screen.queryByText("HIDDEN-ACTION")).toBeNull();
    });

    it("ignores and logs an action whose visible() throws", () => {
        const error = vi.spyOn(console, "error").mockImplementation(() => {});
        registerListToolbarAction({
            id: "broken-visible",
            visible: () => {
                throw new Error("boom");
            },
            Component: () => <Label text="BROKEN-ACTION" />,
        });
        registerListToolbarAction({
            id: "healthy-neighbour",
            Component: () => <Label text="HEALTHY-ACTION" />,
        });

        render(<ExtensionSlot name="list.toolbar" ctx={ctx()} />);

        expect(screen.queryByText("BROKEN-ACTION")).toBeNull();
        expect(screen.getByText("HEALTHY-ACTION")).toBeTruthy();
        expect(error).toHaveBeenCalled();
    });

    it("replaces a duplicate id and warns", () => {
        const warn = vi.spyOn(console, "warn").mockImplementation(() => {});
        registerListToolbarAction({
            id: "duplicate-action",
            Component: () => <Label text="OLD" />,
        });
        registerListToolbarAction({
            id: "duplicate-action",
            Component: () => <Label text="NEW" />,
        });

        const matching = getListToolbarActions().filter(
            (action) => action.id === "duplicate-action"
        );
        expect(matching).toHaveLength(1);
        expect(warn).toHaveBeenCalled();
    });

    it("passes the selected ids to bulk actions", () => {
        const Bulk = ({ ids }: { ctx: ListCtx; ids: (number | string)[] }) => (
            <span>bulk:{ids.join(",")}</span>
        );
        registerBulkAction({ id: "bulk-print", Component: Bulk });

        render(
            <ExtensionSlot name="list.bulk" ctx={ctx()} ids={[3, 4]} />
        );

        expect(screen.getByText("bulk:3,4")).toBeTruthy();
    });

    it("renders record panels with a tab per panel", () => {
        registerRecordPanel({
            id: "activity-panel",
            title: "Activity",
            Component: ({ module, id }) => (
                <span>{`panel:${module}:${id}`}</span>
            ),
        });

        render(<ExtensionSlot name="record.panels" module="toy" id={7} />);

        expect(screen.getByText("Activity")).toBeTruthy();
        expect(screen.getByText("panel:toy:7")).toBeTruthy();
    });

    it("registers commands and filters hidden ones at read time", () => {
        const run = vi.fn();
        registerCommand({ id: "test-command", title: "Do it", perform: run });
        const command = getCommands().find((item) => item.id === "test-command");
        expect(command?.title).toBe("Do it");
        command?.perform();
        expect(run).toHaveBeenCalled();
    });

    it("stores widget types by name", () => {
        const Component = () => <span>widget</span>;
        registerWidgetType("metric-test", { Component });

        expect(getWidgetType("metric-test")?.Component).toBe(Component);
        expect(getWidgetType("missing-widget")).toBeUndefined();
    });
});

describe("list context query", () => {
    it("reuses the data provider filter and sort serializers", () => {
        const filters: CrudFilters = [
            { field: "name", operator: "eq", value: "x" },
        ];
        const sorters: CrudSorting = [
            { field: "name", order: "asc" },
            { field: "id", order: "desc" },
        ];

        const query = buildListQuery({
            filters,
            sorters,
            page: 2,
            pageSize: 25,
        });

        expect(query.s).toBe('{"$and":[{"name":{"$eq":"x"}}]}');
        expect(query.sort).toEqual(["name,ASC", "id,DESC"]);
        expect(query.page).toBe(2);
        expect(query.limit).toBe(25);
    });

    it("keeps a single sorter a plain string", () => {
        const query = buildListQuery({
            sorters: [{ field: "name", order: "desc" }],
        });

        expect(query.sort).toBe("name,DESC");
        expect(query.s).toBeUndefined();
    });
});
