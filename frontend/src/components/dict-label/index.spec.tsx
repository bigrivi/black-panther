import { describe, expect, it, vi } from "vitest";

import { render, screen } from "@testing-library/react";

import { DictLabel, findDictItem } from "./index";

vi.mock("@refinedev/core", () => ({
    useList: () => ({
        result: {
            data: [
                {
                    key: "SYS_USER_GENDER",
                    items: [
                        { id: 11, name: "Male", value: "1", tag: "info" },
                        { id: 12, name: "Female", value: "2", tag: null },
                    ],
                },
            ],
        },
    }),
}));

describe("findDictItem", () => {
    const items = [
        { id: 11, name: "Male", value: "1" },
        { id: 12, name: "Female", value: "2" },
    ];

    it("matches by value and by id", () => {
        expect(findDictItem(items, "1")?.name).toBe("Male");
        expect(findDictItem(items, 12)?.name).toBe("Female");
        expect(findDictItem(items, 99)).toBeUndefined();
        expect(findDictItem(items, null)).toBeUndefined();
    });
});

describe("DictLabel", () => {
    it("renders the dictionary label for a value", () => {
        render(<DictLabel enumKey="SYS_USER_GENDER" value={11} />);
        expect(screen.getByText("Male")).toBeTruthy();
    });

    it("falls back to the raw value when unknown", () => {
        render(<DictLabel enumKey="SYS_USER_GENDER" value="9" fallback="?" />);
        expect(screen.getByText("?")).toBeTruthy();
    });
});
