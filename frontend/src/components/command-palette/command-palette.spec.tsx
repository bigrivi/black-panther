import { describe, expect, it, vi } from "vitest";

import axiosInstance from "@/libs/axios";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { CommandPalette } from "./index";

const { navigate, setMode, createRecord } = vi.hoisted(() => ({
    navigate: vi.fn(),
    setMode: vi.fn(),
    createRecord: vi.fn(),
}));

vi.mock("react-router", () => ({ useNavigate: () => navigate }));

vi.mock("@refinedev/core", () => ({
    useMenu: () => ({
        menuItems: [{ name: "home", label: "Home", route: "/" }],
    }),
    useLogout: () => ({ mutate: vi.fn() }),
    useSetLocale: () => vi.fn(),
    useGetLocale: () => () => "en",
    useGetIdentity: () => ({ data: { permissions: ["home:create"] } }),
    useNavigation: () => ({ create: createRecord }),
}));

vi.mock("@/contexts", async () => {
    const { createContext } = await import("react");
    return { ColorModeContext: createContext({ mode: "light", setMode }) };
});

vi.mock("@/libs/axios", () => ({
    default: { get: vi.fn() },
}));

const records = [
    {
        module: "parameter",
        id: 7,
        title: "Record Seven",
        subtitle: [],
        link: "/parameter/edit/7",
    },
];

const open = () => {
    render(<CommandPalette />);
    fireEvent.keyDown(window, { key: "k", metaKey: true });
    return screen.getByPlaceholderText("Search or run a command");
};

describe("command palette", () => {
    it("opens on Cmd+K and navigates to the picked record", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue({
            data: { items: records },
        });
        const input = open();

        fireEvent.change(input, { target: { value: "Record" } });
        const record = await screen.findByRole(
            "option",
            { name: "Record Seven" },
            { timeout: 2000 }
        );
        expect(input.getAttribute("aria-activedescendant")).toBe(
            "command-option-0"
        );
        expect(screen.getByText("Record", { selector: "mark" })).toBeTruthy();
        await waitFor(() =>
            expect(axiosInstance.get).toHaveBeenCalledWith(
                "/search",
                expect.objectContaining({ params: { q: "Record", limit: 10 } })
            )
        );

        fireEvent.click(record);
        expect(navigate).toHaveBeenCalledWith("/parameter/edit/7");
    });

    it("runs the highlighted command on Enter", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue({ data: { items: [] } });
        const input = open();

        fireEvent.change(input, { target: { value: "dark" } });
        await screen.findByRole("option", { name: "Switch to dark mode" });
        fireEvent.keyDown(input, { key: "Enter" });

        expect(setMode).toHaveBeenCalled();
    });

    it("offers a create command only with the module permission", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue({ data: { items: [] } });
        const input = open();

        fireEvent.change(input, { target: { value: "home" } });
        fireEvent.click(
            await screen.findByRole("option", { name: "New Home" })
        );

        expect(createRecord).toHaveBeenCalledWith("home");
    });

    it("closes on Escape", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue({ data: { items: [] } });
        const input = open();

        fireEvent.keyDown(input, { key: "Escape" });

        await waitFor(() =>
            expect(
                screen.queryByPlaceholderText("Search or run a command")
            ).toBeNull()
        );
    });
});
