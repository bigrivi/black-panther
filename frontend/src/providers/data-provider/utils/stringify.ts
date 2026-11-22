import { BetterCRUDQuery } from "../types";

/**
 * Serialize a BetterCRUD query the way the backend expects.
 *
 * Replaces `query-string`: repeated keys for arrays, no `undefined` values.
 * Uses the platform encoder, so spaces become `+` (decoded back by Starlette)
 * and non-ASCII values are percent-encoded.
 *
 * Args:
 *   query: Query parameters built by handleFilter/handleSort/handlePagination.
 *
 * Returns:
 *   The encoded query string, without a leading `?`.
 */
export const stringify = (query: BetterCRUDQuery): string => {
    const params = new URLSearchParams();
    for (const [key, value] of Object.entries(query)) {
        if (value === undefined) {
            continue;
        }
        if (Array.isArray(value)) {
            value.forEach((item) => params.append(key, item));
        } else {
            params.append(key, String(value));
        }
    }
    return params.toString();
};
