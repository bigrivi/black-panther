import { PropsWithChildren, useMemo } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { DeleteButton, Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { useTable } from "@/hooks";
import { UiField, UiSchema } from "@/interfaces";
import { useCustom, useResource, useTranslate } from "@refinedev/core";
import { CreateButton, EditButton, RefreshButton } from "@refinedev/mui";

import { applyColumnOverride, isFieldHidden } from "../../overrides";

import { columnDefFactory } from "./column-factory";

export const List = ({ children }: PropsWithChildren) => {
    const t = useTranslate();
    const { resource } = useResource();
    const module = resource?.name;
    const { data: listSchemaData } = useCustom<UiSchema>({
        url: `schema/${resource?.name}`,
        method: "get",
        config: {
            query: { type: "list" },
        },
    });

    const listSchema = useMemo(() => {
        if (listSchemaData?.data) {
            return [...listSchemaData.data.fields]
                .filter((field) => !!field.type)
                .filter((field) => !field.readOnly)
                .filter((field) => !field.hideInList)
                .filter((field) => !isFieldHidden(module, field.name))
                .sort((a, b) => b.priority - a.priority);
        }
        return [];
    }, [listSchemaData, module]);

    const columns = useMemo<MRT_ColumnDef<any>[]>(() => {
        return [
            ...listSchema.map(
                (field: UiField): MRT_ColumnDef<any> =>
                    applyColumnOverride(
                        module,
                        field.name,
                        columnDefFactory(field, t)
                    )
            ),
            {
                accessorKey: "actions",
                header: t("table.actions"),
                enableColumnFilter: false,
                enableSorting: false,
                size: 150,
                Cell: function render({ row }) {
                    return (
                        <>
                            <EditButton
                                hideText
                                recordItemId={row.original.id}
                            />
                            <DeleteButton
                                hideText
                                recordItemId={row.original.id}
                            />
                        </>
                    );
                },
            },
        ];
    }, [t, listSchema, module]);

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable({
        columns,
        enableColumnPinning: true,
        enableRowSelection: (row) => true,
        getRowId: (originalRow) => {
            return originalRow.id + "";
        },
        initialState: {
            columnPinning: { right: ["actions"] },
            showColumnFilters: true,
        },
    });

    return (
        <>
            <RefineListView
                headerButtons={(props) => {
                    return [
                        <CreateButton key={"create"} />,
                        <RefreshButton
                            onClick={() => tableQuery.refetch()}
                            key={"refresh"}
                        />,
                    ];
                }}
            >
                <Paper>
                    <MaterialReactTable table={table} />
                </Paper>
            </RefineListView>
            {children}
        </>
    );
};
