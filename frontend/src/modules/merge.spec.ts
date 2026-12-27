import { describe, expect, it } from "vitest";

import { mergeResources } from "./merge";

const t = (key: string, options?: { defaultValue?: string }) =>
    options?.defaultValue ?? key;

const system = [
    { name: "dashboard", list: "/" },
    { name: "user", list: "/users" },
];

describe("module resource merge", () => {
    it("a module resource replaces the generated business entry", () => {
        const declared = [
            {
                name: "toy",
                list: "/toy",
                meta: { label: "自定义", parent: "business_modules" },
            },
        ];

        const list = mergeResources(
            t,
            system,
            [{ module: "toy", name: "toy" }],
            declared
        );

        const toy = list.filter((resource) => resource.name === "toy");
        expect(toy).toHaveLength(1);
        expect(toy[0].meta?.label).toBe("自定义");
    });

    it("generates an entry for a module without a frontend half", () => {
        const list = mergeResources(
            t,
            system,
            [{ module: "note", name: "note" }],
            []
        );

        const note = list.find((resource) => resource.name === "note");
        expect(note?.list).toBe("/note");
        expect(note?.meta?.parent).toBe("business_modules");
    });

    it("adds a module page the backend index does not return", () => {
        const list = mergeResources(
            t,
            system,
            [],
            [{ name: "report", list: "/report" }]
        );

        expect(list.some((resource) => resource.name === "report")).toBe(true);
        expect(
            list.some((resource) => resource.name === "business_modules")
        ).toBe(false);
    });

    it("never duplicates a resource the base already declares", () => {
        const list = mergeResources(
            t,
            system,
            [],
            [{ name: "user", list: "/elsewhere" }]
        );

        expect(
            list.filter((resource) => resource.name === "user")
        ).toHaveLength(1);
    });
});
