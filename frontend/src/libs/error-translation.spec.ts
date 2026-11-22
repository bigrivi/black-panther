import { beforeAll, describe, expect, it } from "vitest";

import i18n from "@/i18n";

import { translateError } from "./axios";

beforeAll(async () => {
    i18n.addResourceBundle(
        "en",
        "translation",
        { errors: { permission: { denied: "You do not have permission" } } },
        true,
        true
    );
    await i18n.changeLanguage("en");
});

describe("translateError", () => {
    it("prefers the translated error code", () => {
        expect(translateError("permission.denied", "没有权限")).toBe(
            "You do not have permission"
        );
    });

    it("falls back to the server message", () => {
        expect(translateError("not.translated", "服务端消息")).toBe(
            "服务端消息"
        );
        expect(translateError(undefined, "服务端消息")).toBe("服务端消息");
        expect(translateError()).toBe("Request failed");
    });
});
