import { beforeEach, describe, expect, it, vi } from "vitest";

import axiosInstance from "@/libs/axios";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { DashboardPage } from "./index";

vi.mock("@refinedev/core", () => ({
    useGetIdentity: () => ({ data: { user_name: "Ada" } }),
    useTranslate: () => (_key: string, options?: { name?: string }) =>
        `Welcome ${options?.name ?? ""}`,
}));

vi.mock("@/libs/axios", () => ({
    default: { get: vi.fn(), post: vi.fn(), put: vi.fn() },
}));

const stored = () =>
    JSON.parse(localStorage.getItem("dashboard.widgets") ?? "[]") as Array<{
        title: string;
        size: string;
        config?: {
            filter?: Array<{ field: string; op: string; value: string | null }>;
        };
    }>;

describe("dashboard editor", () => {
    beforeEach(() => {
        localStorage.clear();
        vi.mocked(axiosInstance.get).mockRejectedValue(new Error("offline"));
        vi.mocked(axiosInstance.post).mockImplementation((url: string) =>
            url === "/dashboards"
                ? Promise.resolve({ data: { data: { id: 5 } } })
                : Promise.reject(new Error("no data"))
        );
    });

    it("shows an error placeholder and still renders other widgets", async () => {
        render(<DashboardPage />);

        expect(
            (await screen.findAllByText("Failed to load")).length
        ).toBeGreaterThan(0);
        expect(screen.getByText("Roles by data scope")).toBeTruthy();
        expect(screen.queryByRole("button", { name: "Add widget" })).toBeNull();
    });

    it("adds, reorders and saves a widget", async () => {
        render(<DashboardPage />);
        await screen.findAllByText("Failed to load");

        fireEvent.click(screen.getByRole("button", { name: "Edit" }));
        fireEvent.click(screen.getByRole("button", { name: "Add widget" }));
        fireEvent.click(screen.getByRole("button", { name: "Add" }));
        await waitFor(() => expect(stored()).toHaveLength(3));
        expect(stored()[2].title).toBe("metric");
        await screen.findByText("metric");

        fireEvent.click(screen.getAllByRole("button", { name: "↑" })[2]);
        await waitFor(() => expect(stored()[1].title).toBe("metric"));

        fireEvent.click(screen.getByRole("button", { name: "Save" }));
        await waitFor(() =>
            expect(axiosInstance.post).toHaveBeenCalledWith(
                "/dashboards",
                expect.objectContaining({ widgets: expect.any(Array) })
            )
        );
        const payload = vi
            .mocked(axiosInstance.post)
            .mock.calls.find(([url]) => url === "/dashboards")?.[1] as {
            widgets: unknown[];
        };
        expect(payload.widgets).toHaveLength(3);
    });

    it("adds a filter condition from the module schema", async () => {
        vi.mocked(axiosInstance.get).mockImplementation((url: string) => {
            if (url === "/schema")
                return Promise.resolve({
                    data: { data: [{ module: "role" }] },
                });
            if (url === "/schema/role")
                return Promise.resolve({
                    data: {
                        data: {
                            fields: [
                                { name: "name", label: "Name", type: "text" },
                            ],
                        },
                    },
                });
            return Promise.reject(new Error("no data"));
        });
        render(<DashboardPage />);
        await screen.findAllByText("Failed to load");

        fireEvent.click(screen.getByRole("button", { name: "Edit" }));
        fireEvent.click(screen.getByRole("button", { name: "Add widget" }));
        await waitFor(() =>
            expect(
                (
                    screen.getByRole("button", {
                        name: "Add filter",
                    }) as HTMLButtonElement
                ).disabled
            ).toBe(false)
        );
        fireEvent.click(screen.getByRole("button", { name: "Add filter" }));
        fireEvent.change(screen.getByLabelText("Value"), {
            target: { value: "admin" },
        });
        fireEvent.click(screen.getByRole("button", { name: "Add" }));

        await waitFor(() => expect(stored()).toHaveLength(3));
        expect(stored()[2].config?.filter).toEqual([
            { field: "name", op: "eq", value: "admin" },
        ]);
    });
});
