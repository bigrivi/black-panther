import { stringify } from "./stringify";

describe("stringify", () => {
    it("repeats the key for array values", () => {
        expect(stringify({ filter: ["a", "b"], sort: ["id,ASC"] })).toBe(
            "filter=a&filter=b&sort=id%2CASC"
        );
    });

    it("drops undefined values but keeps zero", () => {
        expect(stringify({ page: 0, size: undefined })).toBe("page=0");
    });

    it("round-trips filters with spaces, pipes and chinese", () => {
        const filter = "name||$cont||张 三";

        const encoded = stringify({ filter: [filter] });

        expect(new URLSearchParams(encoded).getAll("filter")).toEqual([filter]);
    });
});
