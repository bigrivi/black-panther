import { formatFileSize } from "./common";

describe("formatFileSize", () => {
    it("keeps small files in bytes", () => {
        expect(formatFileSize(0)).toBe("0 B");
        expect(formatFileSize(1023)).toBe("1023 B");
    });

    it("switches unit at each 1024 boundary", () => {
        expect(formatFileSize(1024)).toBe("1.0 KB");
        expect(formatFileSize(1536)).toBe("1.5 KB");
        expect(formatFileSize(5 * 1024 * 1024)).toBe("5.0 MB");
        expect(formatFileSize(3 * 1024 ** 3)).toBe("3.0 GB");
    });

    it("renders a dash for a missing size", () => {
        expect(formatFileSize(null)).toBe("-");
        expect(formatFileSize(undefined)).toBe("-");
    });
});
