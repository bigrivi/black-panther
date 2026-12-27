import { useMemo, useState } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { Paper } from "@/components";
import {
    fieldLabel,
    formatAuditValue,
} from "@/components/change-history/display";
import { Drawer, DrawerContent } from "@/components/drawer";
import { RefineListView } from "@/components/refine-list-view";
import { defaultDataTimeFormat } from "@/constants";
import { useTable } from "@/hooks";
import { IAuditLog } from "@/interfaces";
import { Box, Stack, Typography } from "@mui/material";
import { useTranslate } from "@refinedev/core";
import { DateField, RefreshButton } from "@refinedev/mui";

export const AuditLogList = () => {
    const t = useTranslate();
    const [detail, setDetail] = useState<IAuditLog>();

    const columns = useMemo<MRT_ColumnDef<IAuditLog>[]>(
        () => [
            {
                accessorKey: "created_at",
                accessorFn: (row) => new Date(row.created_at),
                header: t("audit.fields.createdAt"),
                size: 200,
                filterFn: "between",
                filterVariant: "datetime-range",
                Cell: function render({ row }) {
                    return (
                        <DateField
                            value={row.original.created_at}
                            format={defaultDataTimeFormat}
                        />
                    );
                },
            },
            {
                accessorKey: "entity",
                header: t("audit.fields.entity"),
                size: 140,
            },
            {
                accessorKey: "entity_id",
                header: t("audit.fields.entityId"),
                size: 100,
            },
            {
                accessorKey: "action",
                header: t("audit.fields.action"),
                size: 110,
                Cell: function render({ row }) {
                    return t(`audit.actions.${row.original.action}`, {
                        defaultValue: row.original.action,
                    });
                },
            },
            {
                accessorKey: "actor_name",
                header: t("audit.fields.actor"),
                size: 140,
                Cell: function render({ row }) {
                    return (
                        row.original.actor_name ??
                        t(`audit.actors.${row.original.actor_type}`, {
                            defaultValue: row.original.actor_type,
                        })
                    );
                },
            },
            {
                id: "changes",
                header: t("audit.fields.changes"),
                enableSorting: false,
                enableColumnFilter: false,
                Cell: function render({ row }) {
                    const changes = row.original.changes ?? [];
                    return (
                        <Typography variant="body2">
                            {changes
                                .map((change) =>
                                    fieldLabel(
                                        t,
                                        row.original.entity,
                                        change.field
                                    )
                                )
                                .join(", ")}
                        </Typography>
                    );
                },
            },
        ],
        [t]
    );

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable({
        refineCoreProps: { resource: "audit_log" },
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
                title={t("audit.detail.title")}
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
                                label={t("audit.fields.createdAt")}
                                value={detail.created_at}
                            />
                            <DetailItem
                                label={t("audit.fields.entity")}
                                value={`${detail.entity} #${detail.entity_id}`}
                            />
                            <DetailItem
                                label={t("audit.fields.action")}
                                value={t(`audit.actions.${detail.action}`, {
                                    defaultValue: detail.action,
                                })}
                            />
                            <DetailItem
                                label={t("audit.fields.actor")}
                                value={
                                    detail.actor_name ??
                                    t(`audit.actors.${detail.actor_type}`, {
                                        defaultValue: detail.actor_type,
                                    })
                                }
                            />
                            <DetailItem
                                label={t("audit.fields.traceId")}
                                value={detail.trace_id}
                            />
                            <Box>
                                <Typography variant="subtitle2" gutterBottom>
                                    {t("audit.fields.changes")}
                                </Typography>
                                <Stack spacing={1}>
                                    {(detail.changes ?? []).map((change) => (
                                        <Box
                                            key={change.field}
                                            sx={{
                                                p: 1.5,
                                                borderRadius: 1,
                                                bgcolor: "action.hover",
                                            }}
                                        >
                                            <Typography variant="subtitle2">
                                                {fieldLabel(
                                                    t,
                                                    detail.entity,
                                                    change.field
                                                )}
                                            </Typography>
                                            <Typography
                                                variant="body2"
                                                sx={{ wordBreak: "break-all" }}
                                            >
                                                {formatAuditValue(change.old)} →{" "}
                                                {formatAuditValue(change.new)}
                                            </Typography>
                                        </Box>
                                    ))}
                                </Stack>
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
