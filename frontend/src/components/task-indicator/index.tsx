import { useCallback, useEffect, useRef, useState } from "react";

import axiosInstance from "@/libs/axios";
import DownloadIcon from "@mui/icons-material/Download";
import TaskAltIcon from "@mui/icons-material/TaskAlt";
import {
    Badge,
    Box,
    Button,
    Divider,
    IconButton,
    LinearProgress,
    Menu,
    Stack,
    Tooltip,
    Typography,
} from "@mui/material";
import { useTranslate } from "@refinedev/core";

interface TaskResult {
    file_key?: string;
    file_name?: string;
}

interface TaskRow {
    id: number;
    type: string;
    status: "queued" | "running" | "succeeded" | "failed" | "canceled";
    progress: number;
    message?: string | null;
    error?: string | null;
    result?: TaskResult | null;
}

const ACTIVE = new Set(["queued", "running"]);
const ACTIVE_POLL_MS = 2000;
const IDLE_POLL_MS = 10000;

/** Header bell for background tasks: polls only while something is active. */
export const TaskIndicator = () => {
    const t = useTranslate();
    const [tasks, setTasks] = useState<TaskRow[]>([]);
    const [anchor, setAnchor] = useState<HTMLElement | null>(null);
    const timer = useRef<number | undefined>(undefined);
    const stopped = useRef(false);

    const load = useCallback(async () => {
        window.clearTimeout(timer.current);
        try {
            const { data } = await axiosInstance.get("/task", {
                params: { size: 20 },
            });
            if (stopped.current) return;
            const rows: TaskRow[] = data.data.items;
            setTasks(rows);
            const active = rows.some((row) => ACTIVE.has(row.status));
            timer.current = window.setTimeout(
                load,
                active ? ACTIVE_POLL_MS : IDLE_POLL_MS
            );
        } catch {
            if (!stopped.current) {
                timer.current = window.setTimeout(load, IDLE_POLL_MS);
            }
        }
    }, []);

    useEffect(() => {
        stopped.current = false;
        void load();
        return () => {
            stopped.current = true;
            window.clearTimeout(timer.current);
        };
    }, [load]);

    const activeCount = tasks.filter((row) => ACTIVE.has(row.status)).length;

    const cancel = async (id: number) => {
        await axiosInstance.post(`/task/${id}/cancel`);
        await load();
    };

    const download = async (row: TaskRow) => {
        const response = await axiosInstance.get(`/task/${row.id}/result`, {
            responseType: "blob",
        });
        const href = URL.createObjectURL(response.data);
        const link = document.createElement("a");
        link.href = href;
        link.download = row.result?.file_name ?? `task-${row.id}`;
        link.click();
        URL.revokeObjectURL(href);
    };

    return (
        <>
            <Tooltip title={t("taskIndicator.title", "Background tasks")}>
                <IconButton
                    aria-label={t("taskIndicator.title", "Background tasks")}
                    onClick={(event) => {
                        setAnchor(event.currentTarget);
                        void load();
                    }}
                >
                    <Badge badgeContent={activeCount} color="primary">
                        <TaskAltIcon />
                    </Badge>
                </IconButton>
            </Tooltip>
            <Menu
                anchorEl={anchor}
                open={!!anchor}
                onClose={() => setAnchor(null)}
                slotProps={{ paper: { sx: { width: 360 } } }}
            >
                <Box sx={{ px: 2, py: 1 }}>
                    <Typography variant="subtitle2">
                        {t("taskIndicator.title", "Background tasks")}
                    </Typography>
                </Box>
                <Divider />
                {tasks.length === 0 && (
                    <Box sx={{ px: 2, py: 2 }}>
                        <Typography variant="body2" color="text.secondary">
                            {t("taskIndicator.empty", "No tasks yet")}
                        </Typography>
                    </Box>
                )}
                {tasks.map((row) => (
                    <Box key={row.id} sx={{ px: 2, py: 1 }}>
                        <Stack
                            direction="row"
                            justifyContent="space-between"
                            alignItems="center"
                        >
                            <Typography variant="body2" noWrap sx={{ flex: 1 }}>
                                {row.type}
                            </Typography>
                            <Typography
                                variant="caption"
                                color="text.secondary"
                            >
                                {t(
                                    `taskIndicator.status.${row.status}`,
                                    row.status
                                )}
                            </Typography>
                        </Stack>
                        {ACTIVE.has(row.status) && (
                            <LinearProgress
                                variant="determinate"
                                value={row.progress}
                                sx={{ my: 0.5 }}
                            />
                        )}
                        {row.error && (
                            <Typography
                                variant="caption"
                                color="error"
                                display="block"
                            >
                                {row.error}
                            </Typography>
                        )}
                        <Stack direction="row" spacing={1} sx={{ mt: 0.5 }}>
                            {ACTIVE.has(row.status) && (
                                <Button
                                    size="small"
                                    onClick={() => void cancel(row.id)}
                                >
                                    {t("taskIndicator.cancel", "Cancel")}
                                </Button>
                            )}
                            {row.status === "succeeded" &&
                                row.result?.file_key && (
                                    <Button
                                        size="small"
                                        startIcon={<DownloadIcon />}
                                        onClick={() => void download(row)}
                                    >
                                        {t(
                                            "taskIndicator.download",
                                            "Download"
                                        )}
                                    </Button>
                                )}
                        </Stack>
                    </Box>
                ))}
            </Menu>
        </>
    );
};
