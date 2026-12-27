import { useEffect, useState } from "react";
import isEqual from "lodash/isEqual";
import {
    getAllLeafColumnDefs,
    getColumnId,
    getDefaultColumnFilterFn,
    MRT_ColumnDef,
    MRT_ColumnFilterFnsState,
    type MRT_TableInstance,
    type MRT_TableOptions,
    useMaterialReactTable,
} from "material-react-table";
import { MRT_Localization_EN } from "material-react-table/locales/en";
import { MRT_Localization_ZH_HANS } from "material-react-table/locales/zh-Hans";

import { DeleteButton } from "@/components";
import { getModuleOverride } from "@/components/crud/overrides";
import {
    buildListQuery,
    ExtensionSlot,
    getBulkActions,
    type ListCtx,
} from "@/components/extension-points";
import { Stack } from "@mui/material";
import {
    type BaseRecord,
    CrudFilter,
    type CrudSorting,
    type HttpError,
    useGetIdentity,
    useGetLocale,
    useResourceParams,
    useTable as useTableCore,
    type useTableProps as useTablePropsCore,
    type useTableReturnType as useTableReturnTypeCore,
} from "@refinedev/core";
import {
    ColumnFiltersState,
    getCoreRowModel,
    getFilteredRowModel,
    getSortedRowModel,
} from "@tanstack/react-table";

import {
    columnFiltersToCrudFilters,
    crudFiltersToColumnFilters,
    getRemovedFilters,
    useIsFirstRender,
} from "./utils";

export type UseTableReturnType<
    TData extends BaseRecord = BaseRecord,
    TError extends HttpError = HttpError
> = MRT_TableInstance<TData> & {
    refineCore: useTableReturnTypeCore<TData, TError>;
    /** Current request + permissions, for list extension points. */
    listCtx: ListCtx;
};

export type UseTableProps<
    TQueryFnData extends BaseRecord = BaseRecord,
    TError extends HttpError = HttpError,
    TData extends BaseRecord = TQueryFnData
> = {
    refineCoreProps?: useTablePropsCore<TQueryFnData, TError, TData>;
} & Pick<MRT_TableOptions<TData>, "columns"> &
    Partial<Omit<MRT_TableOptions<TData>, "columns">>;

export function useTable<
    TQueryFnData extends BaseRecord = BaseRecord,
    TError extends HttpError = HttpError,
    TData extends BaseRecord = TQueryFnData
>({
    refineCoreProps: {
        pagination: paginationProp,
        ...refineCoreProps
    } = {},
    initialState: reactTableInitialState = {},
    columns,
    ...rest
}: UseTableProps<TQueryFnData, TError, TData>): UseTableReturnType<
    TData,
    TError
> {
    const isFirstRender = useIsFirstRender();
    const locale = useGetLocale();
    const currentLocale = locale();
    const useTableResult = useTableCore<TQueryFnData, TError, TData>({
        ...refineCoreProps,
        pagination: paginationProp ?? { mode: "server" },
    });

    const isServerSideFilteringEnabled =
        (refineCoreProps.filters?.mode || "server") === "server";
    const isServerSideSortingEnabled =
        (refineCoreProps.sorters?.mode || "server") === "server";
    const isPaginationEnabled = (paginationProp?.mode ?? "server") !== "off";

    const {
        tableQuery: { data, isLoading, isRefetching, isError },
        currentPage: current,
        setCurrentPage: setCurrent,
        pageSize: pageSizeCore,
        setPageSize: setPageSizeCore,
        sorters,
        setSorters,
        filters: filtersCore,
        setFilters,
        pageCount,
    } = useTableResult;

    const { resource } = useResourceParams();
    const { data: identity } = useGetIdentity<{ permissions?: string[] }>();
    const moduleName = resource?.name ?? "";
    const permissions = identity?.permissions ?? [];
    const showListExtensions =
        getModuleOverride(moduleName)?.extensions?.toolbar !== false;
    const makeListCtx = (selectedIds: (number | string)[]): ListCtx => ({
        module: moduleName,
        query: buildListQuery({
            filters: filtersCore,
            sorters,
            page: current,
            pageSize: pageSizeCore,
        }),
        selectedIds,
        can: (action) => permissions.includes(`${moduleName}:${action}`),
        refresh: () => {
            void useTableResult.tableQuery.refetch();
        },
    });

    const [columnFilters, setColumnFilters] = useState<ColumnFiltersState>([]);
    const [columnFilterFns, setColumnFilterFns] =
        useState<MRT_ColumnFilterFnsState>(() =>
            Object.assign(
                {},
                ...getAllLeafColumnDefs(columns as MRT_ColumnDef<TData>[]).map(
                    (col) => ({
                        [getColumnId(col)]:
                            col.filterFn instanceof Function
                                ? col.filterFn.name ?? "custom"
                                : col.filterFn ?? getDefaultColumnFilterFn(col),
                    })
                )
            )
        );

    const reactTableResult = useMaterialReactTable<TData>({
        data: data?.data ?? [],
        enableRowNumbers: true,
        localization:
            currentLocale == "zh"
                ? MRT_Localization_ZH_HANS
                : MRT_Localization_EN,
        getCoreRowModel: getCoreRowModel(),
        getSortedRowModel: isServerSideSortingEnabled
            ? undefined
            : getSortedRowModel(),
        getFilteredRowModel: isServerSideFilteringEnabled
            ? undefined
            : getFilteredRowModel(),
        onColumnFiltersChange: setColumnFilters,
        onColumnFilterFnsChange: setColumnFilterFns,
        initialState: {
            pagination: {
                pageIndex: current - 1,
                pageSize: pageSizeCore,
            },
            sorting: sorters.map((sorting) => ({
                id: sorting.field,
                desc: sorting.order === "desc",
            })),
            columnFilters: crudFiltersToColumnFilters({
                columns: columns,
                crudFilters: filtersCore,
            }),
            ...reactTableInitialState,
        },
        pageCount,
        rowCount: data?.total || 0,
        manualPagination: true,
        manualSorting: isServerSideSortingEnabled,
        manualFiltering: isServerSideFilteringEnabled,
        state: {
            isLoading,
            columnFilters,
            showProgressBars: isRefetching,
            showAlertBanner: isError,
            columnFilterFns: columnFilterFns,
        },
        columnFilterDisplayMode: "popover",
        enableColumnFilterModes: true,
        enableGlobalFilter: false,
        layoutMode: "grid",
        muiFilterTextFieldProps: {
            sx: { m: "0.5rem 0", width: "100%" },
            variant: "outlined",
        },
        muiFilterDateTimePickerProps: {
            format: "YYYY-MM-DD HH:mm:ss",
        },
        muiLinearProgressProps: ({ isTopToolbar }) => ({
            color: "secondary",
            variant: "query",
            sx: {
                display: isTopToolbar ? "block" : "none", //hide bottom progress bar
            },
        }),
        positionToolbarAlertBanner: "bottom",
        ...(rest.enableRowSelection && {
            renderToolbarAlertBannerContent: () => null,
            renderTopToolbarCustomActions: ({ table }) => {
                const ids = table
                    .getSelectedRowModel()
                    .flatRows.map((row) => row.original.id!);
                return (
                    <Stack direction="row" spacing={1} alignItems="center">
                        <DeleteButton
                            disabled={ids.length === 0}
                            variant="contained"
                            onSuccess={() => {
                                table.resetRowSelection();
                            }}
                            getRecordItemIds={() => ids}
                        />
                        {showListExtensions && getBulkActions().length > 0 && (
                            <ExtensionSlot
                                name="list.bulk"
                                ctx={makeListCtx(ids)}
                                ids={ids}
                            />
                        )}
                    </Stack>
                );
            },
        }),
        columns,
        ...rest,
    });

    const { state } = reactTableResult.options;
    const { pagination, sorting } = state;
    const { pageIndex, pageSize } = pagination ?? {};

    useEffect(() => {
        if (pageIndex !== undefined) {
            setCurrent(pageIndex + 1);
        }
    }, [pageIndex]);

    useEffect(() => {
        if (pageSize !== undefined) {
            setPageSizeCore(pageSize);
        }
    }, [pageSize]);

    useEffect(() => {
        const next = Object.assign(
            {},
            ...getAllLeafColumnDefs(columns as MRT_ColumnDef<TData>[]).map(
                (col) => ({
                    [getColumnId(col)]:
                        col.filterFn instanceof Function
                            ? col.filterFn.name ?? "custom"
                            : col.filterFn ?? getDefaultColumnFilterFn(col),
                })
            )
        );
        setColumnFilterFns((previous) =>
            isEqual(previous, next) ? previous : next
        );
    }, [columns]);

    useEffect(() => {
        if (sorting !== undefined) {
            const newSorters: CrudSorting = sorting.map((sorting) => ({
                field: sorting.id,
                order: sorting.desc ? "desc" : "asc",
            }));

            if (!isEqual(sorters, newSorters)) {
                setSorters(newSorters);
            }

            if (sorting.length > 0 && isPaginationEnabled && !isFirstRender) {
                setCurrent(1);
            }
        }
    }, [sorting]);

    useEffect(() => {
        const crudFilters: CrudFilter[] = columnFiltersToCrudFilters({
            columnFilters,
            columnFilterFns,
        });

        crudFilters.push(
            ...getRemovedFilters({
                nextFilters: crudFilters,
                coreFilters: filtersCore,
            })
        );
        if (!isEqual(crudFilters, filtersCore)) {
            setFilters(crudFilters);
        }
        if (crudFilters.length > 0 && isPaginationEnabled && !isFirstRender) {
            setCurrent(1);
        }
    }, [columnFilters, columnFilterFns]);

    return {
        ...reactTableResult,
        refineCore: useTableResult,
        listCtx: makeListCtx(
            reactTableResult
                .getSelectedRowModel()
                .flatRows.map((row) => row.original.id!)
        ),
    };
}
