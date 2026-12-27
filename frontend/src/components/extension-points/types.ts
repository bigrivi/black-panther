import type { ComponentType, ReactNode } from "react";

/** The list request as the data provider actually sends it. */
export interface ListCtxQuery {
    s?: string;
    /** One sorter is a plain string; several keep the repeated `sort` shape. */
    sort?: string | string[];
    page?: number;
    limit?: number;
}

/**
 * What a list-page extension may read and do.
 *
 * `query` mirrors the current request, so an export started from the toolbar
 * exports exactly the rows the list is showing.
 */
export interface ListCtx {
    module: string;
    query: ListCtxQuery;
    selectedIds: (number | string)[];
    can: (action: string) => boolean;
    refresh: () => void;
}

export interface ListToolbarAction {
    id: string;
    order?: number;
    visible?: (ctx: ListCtx) => boolean;
    Component: ComponentType<{ ctx: ListCtx }>;
}

export interface BulkAction {
    id: string;
    order?: number;
    visible?: (ctx: ListCtx) => boolean;
    Component: ComponentType<{ ctx: ListCtx; ids: (number | string)[] }>;
}

export interface RecordPanelCtx {
    module: string;
    id: number | string;
}

export interface RecordPanel {
    id: string;
    title: ReactNode;
    order?: number;
    visible?: (ctx: RecordPanelCtx) => boolean;
    Component: ComponentType<RecordPanelCtx>;
}

export interface WidgetDatum {
    label: string | null;
    value: number | string | null;
}

export interface WidgetData {
    status: string;
    /** Absent on forbidden/failed responses; widgets must tolerate it. */
    data?: WidgetDatum[];
    truncated?: boolean;
}

export interface WidgetTypeDef {
    Component: ComponentType<{
        config: Record<string, unknown>;
        data?: WidgetData;
    }>;
    configSchema?: unknown;
    defaultConfig?: Record<string, unknown>;
}

/** Optional `extensions` block a module exports from `src/modules/<name>`. */
export interface ModuleExtensions {
    toolbar?: ListToolbarAction[];
    bulk?: BulkAction[];
    panels?: RecordPanel[];
    widgets?: Record<string, WidgetTypeDef>;
}

export interface AppCommand {
    id: string;
    title: string;
    keywords?: string[];
    visible?: () => boolean;
    perform: () => void;
}
