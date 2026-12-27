import { useMemo } from "react";
import {
    MaterialReactTable,
    MRT_ColumnDef,
    useMaterialReactTable,
} from "material-react-table";

import { DeleteButton, Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { IMenu } from "@/interfaces";
import { Add } from "@mui/icons-material";
import { IconButton } from "@mui/material";
import { useCustom, useGo, useTranslate } from "@refinedev/core";
import {
    BooleanField,
    CreateButton,
    EditButton,
    RefreshButton,
} from "@refinedev/mui";

type MenuRow = IMenu & { subRows?: MenuRow[] };

/** Assemble flat menu rows into the nested shape Material React Table wants. */
const toTree = (rows: IMenu[]): MenuRow[] => {
    const byId = new Map<number, MenuRow>();
    for (const row of rows) {
        byId.set(row.id, { ...row, subRows: [] });
    }
    const roots: MenuRow[] = [];
    for (const row of byId.values()) {
        const parent =
            row.parent_id !== null && row.parent_id !== undefined
                ? byId.get(row.parent_id)
                : undefined;
        if (parent) {
            parent.subRows?.push(row);
        } else {
            roots.push(row);
        }
    }
    const sortRows = (list: MenuRow[]) => {
        list.sort((a, b) => a.sort - b.sort || a.id - b.id);
        list.forEach((row) => row.subRows && sortRows(row.subRows));
    };
    sortRows(roots);
    return roots;
};

/** Menu management as an expandable tree (RuoYi menu page equivalent). */
export const MenuList = ({ children }: { children?: React.ReactNode }) => {
    const t = useTranslate();
    const go = useGo();
    const { result, query } = useCustom<IMenu[]>({
        url: "menu",
        method: "get",
    });

    const tree = useMemo(
        () => toTree(Array.isArray(result?.data) ? result.data : []),
        [result?.data]
    );

    const columns = useMemo<MRT_ColumnDef<MenuRow>[]>(
        () => [
            {
                accessorKey: "name",
                header: t("menus.fields.name", { defaultValue: "Name" }),
                size: 280,
            },
            {
                accessorKey: "label_key",
                header: t("menus.fields.labelKey", {
                    defaultValue: "Label key",
                }),
                size: 220,
            },
            {
                accessorKey: "icon",
                header: t("menus.fields.icon", { defaultValue: "Icon" }),
                size: 130,
            },
            {
                accessorKey: "path",
                header: t("menus.fields.path", { defaultValue: "Path" }),
                size: 180,
            },
            {
                accessorKey: "resource_key",
                header: t("menus.fields.resource", {
                    defaultValue: "Resource",
                }),
                size: 150,
            },
            {
                accessorKey: "sort",
                header: t("menus.fields.sort", { defaultValue: "Sort" }),
                size: 80,
                muiTableBodyCellProps: { align: "right" },
            },
            {
                accessorKey: "visible",
                header: t("menus.fields.visible", {
                    defaultValue: "Visible",
                }),
                size: 90,
                Cell: ({ cell }) => <BooleanField value={cell.getValue()} />,
            },
            {
                accessorKey: "actions",
                header: t("table.actions"),
                enableSorting: false,
                enableColumnFilter: false,
                size: 170,
                Cell: ({ row }) => (
                    <>
                        <IconButton
                            size="small"
                            title={t("menus.actions.addChild", {
                                defaultValue: "Add child",
                            })}
                            onClick={() => {
                                go({
                                    to: `/menu/create?parent_id=${row.original.id}`,
                                    type: "push",
                                });
                            }}
                        >
                            <Add fontSize="small" />
                        </IconButton>
                        <EditButton
                            hideText
                            recordItemId={row.original.id}
                        />
                        <DeleteButton
                            hideText
                            recordItemId={row.original.id}
                        />
                    </>
                ),
            },
        ],
        [go, t]
    );

    const table = useMaterialReactTable({
        columns,
        data: tree,
        getRowId: (row) => String(row.id),
        initialState: { expanded: true },
        enableExpanding: true,
        enablePagination: false,
        enableRowSelection: true,
    });

    return (
        <>
            <RefineListView
                headerButtons={() => [
                    <CreateButton key="create" resource="menu" />,
                    <RefreshButton
                        key="refresh"
                        onClick={() => void query.refetch()}
                    />,
                ]}
            >
                <Paper>
                    <MaterialReactTable table={table} />
                </Paper>
            </RefineListView>
            {children}
        </>
    );
};
