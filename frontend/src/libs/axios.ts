import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

import { API_URL, REFRESH_TOKEN_KEY, TOKEN_KEY } from "@/constants";
import i18n from "@/i18n";
import { HttpError } from "@refinedev/core";

const axiosInstance = axios.create({ baseURL: API_URL });

/**
 * Turn the backend error envelope into text the user can read.
 *
 * `error_code` is stable and translatable (P4-14); `msg` is kept for
 * responses without a code and for locales that have no translation yet.
 */
export function translateError(errorCode?: string, msg?: string): string {
    if (errorCode) {
        const key = `errors.${errorCode}`;
        if (i18n.exists(key)) return i18n.t(key);
    }
    return msg || "Request failed";
}

axiosInstance.interceptors.request.use((config) => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (token && config.headers) {
        config.headers["Authorization"] = `Bearer ${token}`;
    }
    return config;
});

function clearTokens() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(REFRESH_TOKEN_KEY);
}

function redirectToLogin() {
    clearTokens();
    const redirect = window.location.pathname + window.location.search;
    const encodeRedirect = encodeURIComponent(redirect);
    window.location.href =
        window.location.origin + "/login?redirect=" + encodeRedirect;
}

// Single-flight refresh: concurrent 401s share one /auth/token/new call.
let refreshPromise: Promise<string | null> | null = null;

function refreshAccessToken(): Promise<string | null> {
    if (!refreshPromise) {
        refreshPromise = (async () => {
            const refreshToken = localStorage.getItem(REFRESH_TOKEN_KEY);
            if (!refreshToken) return null;
            try {
                // Raw axios so the refresh call bypasses this interceptor.
                const { data } = await axios.post(`${API_URL}/auth/token/new`, {
                    refresh_token: refreshToken,
                    access_token: localStorage.getItem(TOKEN_KEY),
                });
                if (data.code !== 200 || !data.data) return null;
                localStorage.setItem(TOKEN_KEY, data.data.access_token);
                localStorage.setItem(
                    REFRESH_TOKEN_KEY,
                    data.data.refresh_token
                );
                return data.data.access_token as string;
            } catch {
                return null;
            } finally {
                refreshPromise = null;
            }
        })();
    }
    return refreshPromise;
}

axiosInstance.interceptors.response.use(
    (response) => {
        return response.data;
    },
    async (error: AxiosError) => {
        const responseData = error.response?.data as
            | {
                  errors?: HttpError["errors"];
                  msg?: string;
                  error_code?: string;
              }
            | undefined;
        const customError: HttpError = {
            ...error,
            errors: responseData?.errors,
            message: translateError(
                responseData?.error_code,
                responseData?.msg
            ),
            statusCode: error.response?.status ?? 500,
        };
        const status = error.response?.status;
        const original = error.config as InternalAxiosRequestConfig & {
            __isRetry?: boolean;
        };

        if (status === 401 && original && !original.__isRetry) {
            original.__isRetry = true;
            const newToken = await refreshAccessToken();
            if (newToken) {
                original.headers["Authorization"] = `Bearer ${newToken}`;
                return axiosInstance(original);
            }
            redirectToLogin();
            return Promise.resolve(error);
        }

        // 403 means "no permission": surface the error, never log out.
        return Promise.reject(customError);
    }
);

export default axiosInstance;
