import type { BetterCRUDQuery } from "@/providers/data-provider/types";
import { handleFilter, handleSort } from "@/providers/data-provider/utils";
import type { CrudFilters, CrudSorting } from "@refinedev/core";

import type { ListCtxQuery } from "./types";

export interface ListRequestState {
    filters?: CrudFilters;
    sorters?: CrudSorting;
    page?: number;
    pageSize?: number;
}

/**
 * The query the list page is currently requesting.
 *
 * Reuses the data provider's own filter/sort serializers, so "export current
 * view" cannot drift from "what the table shows".
 *
 * Args:
 *   state: The active filters, sorters and pagination of the list.
 *
 * Returns:
 *   `s`, `sort`, `page` and `limit` as they appear in the request.
 */
export function buildListQuery({
    filters,
    sorters,
    page,
    pageSize,
}: ListRequestState): ListCtxQuery {
    let query: BetterCRUDQuery = {};
    query = handleFilter(query, filters);
    query = handleSort(query, sorters);

    const sort = query.sort;
    return {
        s: query.s,
        // One sorter stays a plain string; several keep the repeated-key shape.
        sort: sort && sort.length > 1 ? sort : sort?.[0],
        page,
        limit: pageSize,
    };
}
