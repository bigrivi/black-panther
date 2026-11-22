import { describe, expect, it } from "vitest";

import { addTab, neighborHref, type OpenTab,pagePath } from "./tabs";

const tab = (path: string, href = path): OpenTab => ({ path, href });

describe("pagePath", () => {
    it("collapses detail routes into their list page", () => {
        expect(pagePath("/users/edit/3")).toBe("/users");
        expect(pagePath("/users")).toBe("/users");
        expect(pagePath("/")).toBe("/");
    });
});

describe("addTab", () => {
    it("appends a new page and keeps the last visited url", () => {
        const tabs = addTab([tab("/users")], "/roles", "/roles?filter=a");

        expect(tabs).toEqual([tab("/users"), tab("/roles", "/roles?filter=a")]);

        const revisited = addTab(tabs, "/roles", "/roles?filter=b");
        expect(revisited).toEqual([
            tab("/users"),
            tab("/roles", "/roles?filter=b"),
        ]);
    });

    it("drops the oldest inactive tab past the limit", () => {
        const tabs = ["/", "/a", "/b"].map((path) => tab(path));

        expect(addTab(tabs, "/c", "/c", 3)).toEqual([
            tab("/a"),
            tab("/b"),
            tab("/c"),
        ]);
    });
});

describe("neighborHref", () => {
    it("moves to the right neighbour, then to the last tab", () => {
        const tabs = [tab("/a"), tab("/b"), tab("/c")];

        expect(neighborHref(tabs, "/b")).toBe("/c");
        expect(neighborHref(tabs, "/c")).toBe("/b");
        expect(neighborHref([tab("/a")], "/a")).toBe("/");
    });
});
