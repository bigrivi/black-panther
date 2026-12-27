import { PropsWithChildren, useMemo } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { DeleteButton, Paper } from "@/components";
import { ExtensionSlot, getListToolbarActions } from "@/components/extension-points";
import { RefineListView } from "@/components/refine-list-view";
import { useTable } from "@/hooks";
import { UiField, UiSchema } from "@/interfaces";
import { Box } from "@mui/material";
import { useCustom, useResourceParams, useTranslate } from "@refinedev/core";
import { CreateButton, EditButton, RefreshButton } from "@refinedev/mui";

import {
    applyColumnOverride,
    getModuleOverride,
    isFieldHidden,
} from "../../overrides";

import { columnDefFactory } from "./column-factory";

export const List = ({ children }: PropsWithChildren) => {
    const t = useTranslate();
    const { resource } = useResourceParams();
    const module = resource?.name;
    const { result: listSchemaData } = useCustom<UiSchema>({
        url: `schema/${resource?.name}`,
        method: "get",
        config: {
            query: { type: "list" },
        },
    });

    const listSchema = useMemo(() => {
        if (Array.isArray(listSchemaData?.data?.fields)) {
            return [...listSchemaData.data.fields]
                .filter((field) => !!field.type)
                .filter((field) => !field.readOnly)
                .filter((field) => !field.hideInList)
                .filter((field) => !isFieldHidden(module, field.name))
                .sort((a, b) => b.priority - a.priority);
        }
        return [];
    }, [listSchemaData?.data, module]);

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
                    const extensionsEnabled =
                        getModuleOverride(module)?.extensions?.toolbar !==
                        false;
                    return [
                        <CreateButton key={"create"} />,
                        ...(extensionsEnabled &&
                        getListToolbarActions().length > 0
                            ? [
                                  <Box
                                      key={"extensions"}
                                      sx={{
                                          display: "flex",
                                          alignItems: "center",
                                          gap: 1,
                                      }}
                                  >
                                      <ExtensionSlot
                                          name="list.toolbar"
                                          ctx={table.listCtx}
                                      />
                                  </Box>,
                              ]
                            : []),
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
