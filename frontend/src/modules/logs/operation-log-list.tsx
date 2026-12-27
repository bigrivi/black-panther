import { useMemo, useState } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { Paper } from "@/components";
import { Drawer, DrawerContent } from "@/components/drawer";
import { RefineListView } from "@/components/refine-list-view";
import { defaultDataTimeFormat } from "@/constants";
import { useTable } from "@/hooks";
import { IOperationLog } from "@/interfaces";
import { Box, Stack, Typography } from "@mui/material";
import { useTranslate } from "@refinedev/core";
import { DateField, RefreshButton } from "@refinedev/mui";

import { LogStatus } from "./log-status";

export const OperationLogList = () => {
    const t = useTranslate();
    const [detail, setDetail] = useState<IOperationLog>();

    const columns = useMemo<MRT_ColumnDef<IOperationLog>[]>(
        () => [
            {
                accessorKey: "operation_time",
                accessorFn: (row) => new Date(row.operation_time),
                header: t("logs.fields.operationTime"),
                size: 200,
                filterFn: "between",
                filterVariant: "datetime-range",
                Cell: function render({ row }) {
                    return (
                        <DateField
                            value={row.original.operation_time}
                            format={defaultDataTimeFormat}
                        />
                    );
                },
            },
            {
                accessorKey: "user_name",
                header: t("logs.fields.userName"),
                size: 140,
            },
            {
                accessorKey: "method",
                header: t("logs.fields.method"),
                size: 100,
            },
            {
                accessorKey: "path",
                header: t("logs.fields.path"),
                size: 220,
            },
            {
                accessorKey: "title",
                header: t("logs.fields.title"),
                size: 200,
            },
            {
                accessorKey: "ip",
                header: t("logs.fields.ip"),
                size: 150,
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
                accessorKey: "code",
                header: t("logs.fields.code"),
                size: 100,
            },
            {
                accessorKey: "cost_time",
                header: t("logs.fields.costTime"),
                size: 110,
                Cell: function render({ row }) {
                    return `${Math.round(row.original.cost_time)} ms`;
                },
            },
        ],
        [t]
    );

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable({
        refineCoreProps: { resource: "operation_log" },
        columns,
        muiTableBodyRowProps: ({ row }) => ({
            onClick: () => setDetail(row.original),
            sx: { cursor: "pointer" },
        }),
    });

    return (
        <>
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
            <Drawer
                open={!!detail}
                title={t("logs.detail.title")}
                anchor="right"
                onClose={() => setDetail(undefined)}
                slotProps={{
                    paper: { sx: { width: { sm: "100%", md: 616 } } },
                }}
            >
                <DrawerContent>
                    {detail && (
                        <Stack spacing={2}>
                            <DetailItem
                                label={t("logs.fields.operationTime")}
                                value={detail.operation_time}
                            />
                            <DetailItem
                                label={t("logs.fields.userName")}
                                value={detail.user_name}
                            />
                            <DetailItem
                                label={t("logs.fields.title")}
                                value={detail.title}
                            />
                            <DetailItem
                                label={t("logs.fields.path")}
                                value={`${detail.method} ${detail.path}`}
                            />
                            <DetailItem
                                label={t("logs.fields.ip")}
                                value={detail.ip}
                            />
                            <DetailItem
                                label={t("logs.fields.code")}
                                value={detail.code}
                            />
                            <DetailItem
                                label={t("logs.fields.msg")}
                                value={detail.msg}
                            />
                            <Box>
                                <Typography variant="subtitle2" gutterBottom>
                                    {t("logs.fields.args")}
                                </Typography>
                                <Box
                                    component="pre"
                                    sx={{
                                        m: 0,
                                        p: 2,
                                        borderRadius: 1,
                                        bgcolor: "action.hover",
                                        fontSize: 12,
                                        overflow: "auto",
                                    }}
                                >
                                    {JSON.stringify(detail.args ?? {}, null, 2)}
                                </Box>
                            </Box>
                        </Stack>
                    )}
                </DrawerContent>
            </Drawer>
        </>
    );
};

const DetailItem = ({
    label,
    value,
}: {
    label: string;
    value?: string | null;
}) => (
    <Stack direction="row" spacing={2}>
        <Typography variant="subtitle2" sx={{ minWidth: 120 }}>
            {label}
        </Typography>
        <Typography variant="body2" sx={{ wordBreak: "break-all" }}>
            {value ?? "-"}
        </Typography>
    </Stack>
);
