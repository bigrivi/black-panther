import axios, { InternalAxiosRequestConfig } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { REFRESH_TOKEN_KEY, TOKEN_KEY } from "@/constants";

import axiosInstance from "./axios";

type AdapterConfig = InternalAxiosRequestConfig;

function authHeader(config: AdapterConfig): string | null {
    const headers = config.headers as unknown as {
        get?: (name: string) => string | null;
        Authorization?: string;
    } | null;
    return headers?.get?.("Authorization") ?? headers?.Authorization ?? null;
}

function httpError(config: AdapterConfig, status: number) {
    return Object.assign(new Error(`HTTP ${status}`), {
        config,
        response: { status, data: {} },
    });
}

function success(config: AdapterConfig) {
    return {
        data: { url: config.url },
        status: 200,
        statusText: "OK",
        headers: {},
        config,
    };
}

beforeEach(() => {
    localStorage.clear();
    vi.restoreAllMocks();
});

describe("auth interceptors", () => {
    it("refreshes once for concurrent 401s and retries both requests", async () => {
        localStorage.setItem(TOKEN_KEY, "expired");
        localStorage.setItem(REFRESH_TOKEN_KEY, "refresh");
        const post = vi.spyOn(axios, "post").mockResolvedValue({
            data: {
                code: 200,
                data: { access_token: "fresh", refresh_token: "r2" },
            },
        } as never);

        let expiredResponses = 2;
        axiosInstance.defaults.adapter = async (config) => {
            if (authHeader(config) === "Bearer fresh") {
                return success(config);
            }
            expiredResponses -= 1;
            throw httpError(config, 401);
        };

        const responses = await Promise.all([
            axiosInstance.get("/thing"),
            axiosInstance.get("/thing"),
        ]);

        expect(expiredResponses).toBe(0);
        expect(post).toHaveBeenCalledTimes(1);
        expect(responses).toEqual([{ url: "/thing" }, { url: "/thing" }]);
        expect(localStorage.getItem(TOKEN_KEY)).toBe("fresh");
        expect(localStorage.getItem(REFRESH_TOKEN_KEY)).toBe("r2");
    });

    it("surfaces 403 without logging the user out", async () => {
        localStorage.setItem(TOKEN_KEY, "keep");
        localStorage.setItem(REFRESH_TOKEN_KEY, "keep-refresh");
        axiosInstance.defaults.adapter = async (config) => {
            throw httpError(config, 403);
        };

        await expect(axiosInstance.get("/thing")).rejects.toMatchObject({
            statusCode: 403,
            message: "Request failed",
        });

        expect(localStorage.getItem(TOKEN_KEY)).toBe("keep");
        expect(localStorage.getItem(REFRESH_TOKEN_KEY)).toBe("keep-refresh");
    });
});
