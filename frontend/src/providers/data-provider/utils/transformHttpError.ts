import type { HttpError } from "@refinedev/core";

import { transformErrorMessages } from "./transformErrorMessages";

export const transformHttpError = (err: any): HttpError => {
    // The axios interceptor already rejects with a translated HttpError.
    if (err?.statusCode !== undefined && err?.message !== undefined) {
        return err;
    }

    const error = err?.response?.data?.error || {};

    const message = error?.message;
    const statusCode = error?.status;
    const errorMessages = error?.details?.errors || [];

    const httpError: HttpError = {
        statusCode,
        message,
        errors: transformErrorMessages(errorMessages),
    };

    return httpError;
};
