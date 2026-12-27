import { describe, expect, it } from "vitest";

import { handlePagination } from "./handlePagination";

describe("handlePagination", () => {
    it("maps currentPage/pageSize to page/size in server mode", () => {
        expect(
            handlePagination({}, { currentPage: 3, pageSize: 25, mode: "server" })
        ).toEqual({ page: 3, size: 25 });
    });

    it("defaults to page 1 size 10", () => {
        expect(handlePagination({}, undefined)).toEqual({ page: 1, size: 10 });
        expect(handlePagination({}, {})).toEqual({ page: 1, size: 10 });
    });

    it("leaves the query untouched when pagination is off", () => {
        expect(
            handlePagination(
                { page: 9 },
                { currentPage: 2, mode: "off" }
            )
        ).toEqual({ page: 9 });
    });
});
