import { describe, expect, it } from "vitest";

import { addTab, keepSide, neighborHref, type OpenTab,pagePath } from "./tabs";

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


describe("keepSide", () => {
    const tabs = ["/a", "/b", "/c", "/d"].map((path) => tab(path));

    it("keeps the target and everything to its right", () => {
        expect(keepSide(tabs, "/c", "left")).toEqual([tab("/c"), tab("/d")]);
    });

    it("keeps the target and everything to its left", () => {
        expect(keepSide(tabs, "/b", "right")).toEqual([tab("/a"), tab("/b")]);
    });

    it("is a no-op for an unknown path or an edge tab", () => {
        expect(keepSide(tabs, "/missing", "left")).toEqual(tabs);
        expect(keepSide(tabs, "/a", "left")).toEqual(tabs);
        expect(keepSide(tabs, "/d", "right")).toEqual(tabs);
    });
});
