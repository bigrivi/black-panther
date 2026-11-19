import { useMemo } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { defaultDataTimeFormat } from "@/constants";
import { useTable } from "@/hooks";
import { ILoginLog } from "@/interfaces";
import { useTranslate } from "@refinedev/core";
import { DateField, RefreshButton } from "@refinedev/mui";

import { LogStatus } from "./log-status";

export const LoginLogList = () => {
    const t = useTranslate();

    const columns = useMemo<MRT_ColumnDef<ILoginLog>[]>(
        () => [
            {
                accessorKey: "login_time",
                accessorFn: (row) => new Date(row.login_time),
                header: t("logs.fields.loginTime"),
                size: 200,
                filterFn: "between",
                filterVariant: "datetime-range",
                Cell: function render({ row }) {
                    return (
                        <DateField
                            value={row.original.login_time}
                            format={defaultDataTimeFormat}
                        />
                    );
                },
            },
            {
                accessorKey: "user_name",
                header: t("logs.fields.userName"),
                size: 160,
            },
            {
                accessorKey: "ip",
                header: t("logs.fields.ip"),
                size: 150,
            },
            {
                accessorKey: "browser",
                header: t("logs.fields.browser"),
                size: 140,
            },
            {
                accessorKey: "os",
                header: t("logs.fields.os"),
                size: 140,
            },
            {
                accessorKey: "device",
                header: t("logs.fields.device"),
                size: 140,
            },
            {
                accessorKey: "status",
                header: t("logs.fields.status"),
                size: 120,
                filterVariant: "select",
                filterSelectOptions: [
                    { label: t("logs.status.success"), value: "1" },
                    { label: t("logs.status.failure"), value: "0" },
                ],
                Cell: function render({ row }) {
                    return <LogStatus value={row.original.status} />;
                },
            },
            {
                accessorKey: "msg",
                header: t("logs.fields.msg"),
                size: 240,
            },
        ],
        [t]
    );

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable({
        refineCoreProps: { resource: "login_log" },
        columns,
    });

    return (
        <RefineListView
            headerButtons={() => [
                <RefreshButton
                    key={"refresh"}
                    onClick={() => tableQuery.refetch()}
                />,
            ]}
        >
            <Paper>
                <MaterialReactTable table={table} />
            </Paper>
        </RefineListView>
    );
};
