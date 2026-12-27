import { useCallback, useMemo, useState } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { Paper } from "@/components";
import { Drawer, DrawerContent, DrawerFooter } from "@/components/drawer";
import { RefineListView } from "@/components/refine-list-view";
import { defaultDataTimeFormat } from "@/constants";
import { useTable } from "@/hooks";
import { IJob, IJobLog } from "@/interfaces";
import { History, PlayArrow } from "@mui/icons-material";
import {
    Box,
    Button,
    Chip,
    IconButton,
    MenuItem,
    Stack,
    Switch,
    TextField,
    Typography,
} from "@mui/material";
import {
    HttpError,
    useCan,
    useCustom,
    useCustomMutation,
    useHandleNotification,
    useInvalidate,
    useTranslate,
} from "@refinedev/core";
import { DateField, RefreshButton } from "@refinedev/mui";

const statusColor = (status?: string | null) =>
    status === "success"
        ? "success"
        : status === "failure"
        ? "error"
        : "default";

const CRON_PRESETS = [
    { value: "* * * * *", label: "everyMinute" },
    { value: "0 * * * *", label: "hourly" },
    { value: "0 0 * * *", label: "dailyMidnight" },
    { value: "0 0 * * 1", label: "weeklyMonday" },
    { value: "0 0 1 * *", label: "monthlyFirst" },
];

export const JobList = () => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const invalidate = useInvalidate();
    const [editing, setEditing] = useState<IJob>();
    const [crontab, setCrontab] = useState("");
    const [logsFor, setLogsFor] = useState<IJob>();
    const { data: canUpdate } = useCan({ resource: "job", action: "update" });
    const { data: canRun } = useCan({ resource: "job", action: "run" });
    const { data: canReadLogs } = useCan({
        resource: "job_log",
        action: "list",
    });
    const { mutateAsync: saveJob } = useCustomMutation();
    const { mutateAsync: runJob } = useCustomMutation();

    const logs = useCustom<IJobLog[]>({
        url: "job_log",
        method: "get",
        config: { query: { job_id: logsFor?.job_id, limit: 50 } },
        queryOptions: { enabled: !!logsFor },
    });

    const refresh = useCallback(
        () => invalidate({ resource: "job", invalidates: ["list"] }),
        [invalidate]
    );

    const onToggle = useCallback(
        async (job: IJob, enabled: boolean) => {
            try {
                await saveJob({
                    url: `job/${job.job_id}`,
                    method: "put",
                    values: { enabled },
                });
                await refresh();
            } catch (error) {
                handleNotification?.({
                    type: "error",
                    message:
                        (error as HttpError)?.message ??
                        t("jobs.messages.saveFailed"),
                    key: "job-save",
                });
            }
        },
        [handleNotification, refresh, saveJob, t]
    );

    const onSaveCron = useCallback(async () => {
        if (!editing) {
            return;
        }
        try {
            await saveJob({
                url: `job/${editing.job_id}`,
                method: "put",
                values: { crontab },
            });
            handleNotification?.({
                type: "success",
                message: t("jobs.messages.saved"),
                key: "job-save",
            });
            setEditing(undefined);
            await refresh();
        } catch (error) {
            handleNotification?.({
                type: "error",
                message:
                    (error as HttpError)?.message ??
                    t("jobs.messages.cronInvalid"),
                key: "job-save",
            });
        }
    }, [crontab, editing, handleNotification, refresh, saveJob, t]);

    const onRun = useCallback(
        async (job: IJob) => {
            try {
                const result = await runJob({
                    url: `job/${job.job_id}/run`,
                    method: "post",
                    values: {},
                });
                const status = (result.data as { status: string }).status;
                handleNotification?.({
                    type: status === "failure" ? "error" : "success",
                    message: t(`jobs.status.${status}`, {
                        defaultValue: status,
                    }),
                    key: "job-run",
                });
                await refresh();
            } catch (error) {
                handleNotification?.({
                    type: "error",
                    message:
                        (error as HttpError)?.message ??
                        t("jobs.messages.runFailed"),
                    key: "job-run",
                });
            }
        },
        [handleNotification, refresh, runJob, t]
    );

    const columns = useMemo<MRT_ColumnDef<IJob>[]>(
        () => [
            {
                accessorKey: "job_id",
                header: t("jobs.fields.jobId"),
                size: 240,
            },
            {
                accessorKey: "crontab",
                header: t("jobs.fields.crontab"),
                size: 160,
                Cell: ({ row }) => (
                    <Box
                        component="code"
                        sx={{ fontSize: 13, whiteSpace: "nowrap" }}
                    >
                        {row.original.crontab ?? "-"}
                    </Box>
                ),
            },
            {
                accessorKey: "next_run_at",
                header: t("jobs.fields.nextRunAt"),
                size: 200,
                Cell: ({ row }) =>
                    row.original.next_run_at ? (
                        <DateField
                            value={row.original.next_run_at}
                            format={defaultDataTimeFormat}
                        />
                    ) : (
                        "-"
                    ),
            },
            {
                accessorKey: "enabled",
                header: t("jobs.fields.enabled"),
                size: 100,
                Cell: ({ row }) => (
                    <Switch
                        size="small"
                        checked={!!row.original.enabled}
                        disabled={!canUpdate?.can}
                        onChange={(_, checked) =>
                            onToggle(row.original, checked)
                        }
                    />
                ),
            },
            {
                accessorKey: "last_run_at",
                header: t("jobs.fields.lastRunAt"),
                size: 200,
                Cell: ({ row }) =>
                    row.original.last_run_at ? (
                        <DateField
                            value={row.original.last_run_at}
                            format={defaultDataTimeFormat}
                        />
                    ) : (
                        "-"
                    ),
            },
            {
                accessorKey: "last_status",
                header: t("jobs.fields.lastStatus"),
                size: 110,
                Cell: ({ row }) =>
                    row.original.last_status ? (
                        <Chip
                            size="small"
                            variant="outlined"
                            color={statusColor(row.original.last_status)}
                            label={t(
                                `jobs.status.${row.original.last_status}`,
                                { defaultValue: row.original.last_status }
                            )}
                        />
                    ) : (
                        "-"
                    ),
            },
            {
                accessorKey: "actions",
                header: t("table.actions"),
                size: 140,
                Cell: ({ row }) => (
                    <Stack direction="row" alignItems="center">
                        {canUpdate?.can && (
                            <Button
                                size="small"
                                onClick={() => {
                                    setEditing(row.original);
                                    setCrontab(row.original.crontab ?? "");
                                }}
                            >
                                {t("jobs.actions.editCron")}
                            </Button>
                        )}
                        {canRun?.can && (
                            <IconButton
                                title={t("jobs.actions.run")}
                                onClick={() => onRun(row.original)}
                            >
                                <PlayArrow fontSize="small" />
                            </IconButton>
                        )}
                        {canReadLogs?.can && (
                            <IconButton
                                title={t("jobs.actions.logs")}
                                onClick={() => setLogsFor(row.original)}
                            >
                                <History fontSize="small" />
                            </IconButton>
                        )}
                    </Stack>
                ),
            },
        ],
        [canReadLogs?.can, canRun?.can, canUpdate?.can, onRun, onToggle, t]
    );

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable<IJob>({
        refineCoreProps: { resource: "job", pagination: { mode: "off" } },
        columns,
        enableColumnFilters: false,
        enableSorting: false,
    });

    return (
        <>
            <RefineListView
                headerButtons={() => [
                    <RefreshButton
                        key="refresh"
                        onClick={() => tableQuery.refetch()}
                    />,
                ]}
            >
                <Paper>
                    <MaterialReactTable table={table} />
                </Paper>
            </RefineListView>

            <Drawer
                open={!!editing}
                title={t("jobs.cron.title")}
                anchor="right"
                onClose={() => setEditing(undefined)}
                slotProps={{
                    paper: { sx: { width: { sm: "100%", md: "616px" } } },
                }}
            >
                <DrawerContent>
                    <TextField
                        select
                        fullWidth
                        margin="dense"
                        label={t("jobs.cron.preset")}
                        value=""
                        onChange={(event) => {
                            if (event.target.value) {
                                setCrontab(event.target.value);
                            }
                        }}
                    >
                        <MenuItem value="" disabled>
                            {t("jobs.cron.presetPlaceholder")}
                        </MenuItem>
                        {CRON_PRESETS.map((preset) => (
                            <MenuItem key={preset.value} value={preset.value}>
                                {t(`jobs.cron.presets.${preset.label}`, {
                                    defaultValue: preset.value,
                                })}
                            </MenuItem>
                        ))}
                    </TextField>
                    <TextField
                        autoFocus
                        fullWidth
                        margin="dense"
                        label={t("jobs.fields.crontab")}
                        helperText={t("jobs.cron.help")}
                        value={crontab}
                        onChange={(event) => setCrontab(event.target.value)}
                    />
                </DrawerContent>
                <DrawerFooter>
                    <Button onClick={() => setEditing(undefined)}>
                        {t("buttons.cancel")}
                    </Button>
                    <Button variant="contained" onClick={onSaveCron}>
                        {t("buttons.save")}
                    </Button>
                </DrawerFooter>
            </Drawer>

            <Drawer
                open={!!logsFor}
                title={t("jobs.logs.title", { job: logsFor?.job_id })}
                anchor="right"
                onClose={() => setLogsFor(undefined)}
                slotProps={{
                    paper: { sx: { width: { sm: "100%", md: 616 } } },
                }}
            >
                <DrawerContent>
                    <Stack spacing={1}>
                        {(Array.isArray(logs.result?.data) ? logs.result.data : []).length === 0 && (
                            <Typography variant="body2" color="text.secondary">
                                {t("jobs.logs.empty")}
                            </Typography>
                        )}
                        {(Array.isArray(logs.result?.data) ? logs.result.data : []).map((log) => (
                            <Box
                                key={log.id}
                                sx={{
                                    p: 1.5,
                                    borderRadius: 1,
                                    bgcolor: "action.hover",
                                }}
                            >
                                <Stack
                                    direction="row"
                                    spacing={1}
                                    alignItems="center"
                                >
                                    <Chip
                                        size="small"
                                        variant="outlined"
                                        color={statusColor(log.status)}
                                        label={t(`jobs.status.${log.status}`, {
                                            defaultValue: log.status,
                                        })}
                                    />
                                    <Typography
                                        variant="body2"
                                        color="text.secondary"
                                    >
                                        {log.started_at} → {log.ended_at ?? "-"}
                                    </Typography>
                                </Stack>
                                {log.error && (
                                    <Typography
                                        variant="body2"
                                        sx={{ mt: 0.5, wordBreak: "break-all" }}
                                    >
                                        {log.error}
                                    </Typography>
                                )}
                            </Box>
                        ))}
                    </Stack>
                </DrawerContent>
            </Drawer>
        </>
    );
};
