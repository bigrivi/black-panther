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

    it("edits and deletes an own comment", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue({
            data: {
                data: {
                    items: [
                        {
                            kind: "comment",
                            id: "c1",
                            comment_id: 7,
                            author: "alice",
                            body: "hi",
                            created_at: "2026-01-01T00:00:00",
                            can_edit: true,
                            can_delete: true,
                        },
                    ],
                    next_cursor: null,
                },
            },
        });
        vi.mocked(axiosInstance.put).mockResolvedValue({ data: {} });
        vi.mocked(axiosInstance.delete).mockResolvedValue({ data: {} });
        render(<ActivityPanel module="toy" id={1} />);

        fireEvent.click(await screen.findByText("Edit"));
        fireEvent.change(screen.getByDisplayValue("hi"), {
            target: { value: "edited" },
        });
        fireEvent.click(screen.getByText("Save"));
        await waitFor(() =>
            expect(axiosInstance.put).toHaveBeenCalledWith(
                "/activity/comments/7",
                { body: "edited" }
            )
        );

        fireEvent.click(screen.getByText("Delete"));
        await waitFor(() =>
            expect(axiosInstance.delete).toHaveBeenCalledWith(
                "/activity/comments/7"
            )
        );
    });

    it("uploads an attachment and sends its id", async () => {
        vi.mocked(axiosInstance.get).mockResolvedValue(timeline("hi"));
        vi.mocked(axiosInstance.post).mockImplementation(async (url: string) =>
            url === "/attachment_file/upload"
                ? { data: { data: { id: 9, name: "note.txt" } } }
                : { data: {} }
        );
        render(<ActivityPanel module="toy" id={1} />);

        const file = new File(["hello"], "note.txt", { type: "text/plain" });
        const input = document.querySelector(
            'input[type="file"]'
        ) as HTMLInputElement;
        fireEvent.change(input, { target: { files: [file] } });
        await screen.findByText("note.txt");

        fireEvent.change(
            screen.getByPlaceholderText("Write a comment (plain text)"),
            { target: { value: "see file" } }
        );
        fireEvent.click(screen.getByText("Comment"));
        await waitFor(() =>
            expect(axiosInstance.post).toHaveBeenCalledWith(
                "/activity/toy/1/comments",
                expect.objectContaining({ attachment_ids: [9] })
            )
        );
    });
});
