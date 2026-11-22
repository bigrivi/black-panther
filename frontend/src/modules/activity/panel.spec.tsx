import { describe, expect, it, vi } from "vitest";

import axiosInstance from "@/libs/axios";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";

import { ActivityPanel } from "./panel";

vi.mock("@refinedev/core", () => ({
    useTranslate: () => (key: string, fallback?: string) => fallback ?? key,
}));

vi.mock("@/libs/axios", () => ({
    default: { get: vi.fn(), post: vi.fn(), put: vi.fn(), delete: vi.fn() },
}));

const timeline = (body: string) => ({
    data: {
        data: {
            items: [
                {
                    kind: "comment",
                    id: "c1",
                    comment_id: 1,
                    author: "alice",
                    body,
                    created_at: "2026-01-01T00:00:00",
                },
            ],
            next_cursor: null,
        },
    },
});

describe("activity panel", () => {
    it("renders comment bodies as text, never as markup", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue(
            timeline('<img src=x onerror="alert(1)">')
        );
        render(<ActivityPanel module="toy" id={1} />);

        await screen.findByText('<img src=x onerror="alert(1)">');
        expect(document.querySelector("img")).toBeNull();
    });

    it("suggests users after @ and inserts the pick", async () => {
        vi.mocked(axiosInstance.get).mockImplementation(async (url: string) =>
            url.endsWith("/mentionable")
                ? { data: { data: [{ id: 5, name: "Alice" }] } }
                : timeline("hi")
        );
        render(<ActivityPanel module="toy" id={1} />);
        const input = screen.getByPlaceholderText(
            "Write a comment (plain text)"
        ) as HTMLTextAreaElement;

        fireEvent.change(input, { target: { value: "@al" } });
        fireEvent.click(await screen.findByText("Alice"));

        await waitFor(() => expect(input.value).toBe("@Alice "));
    });
});
