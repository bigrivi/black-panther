import { Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { Refresh } from "@mui/icons-material";
import { Button, Grid, LinearProgress, Stack, Typography } from "@mui/material";
import { useCustom, useTranslate } from "@refinedev/core";

type ServerInfo = {
    hostname?: string;
    platform?: string;
    python?: string;
    cpu_count?: number;
    load_average?: number[] | null;
    disk?: { path: string; total: number; used: number; free: number };
    process_rss_mb?: number;
    process_uptime_seconds?: number;
};

type CacheInfo = {
    available: boolean;
    redis_version?: string;
    uptime_seconds?: number;
    used_memory_human?: string;
    connected_clients?: number;
    ops_per_second?: number;
    keyspace_hits?: number;
    keyspace_misses?: number;
    keys?: number;
};

const formatBytes = (bytes?: number): string => {
    if (!bytes) {
        return "-";
    }
    const units = ["B", "KB", "MB", "GB", "TB"];
    let value = bytes;
    let unit = 0;
    while (value >= 1024 && unit < units.length - 1) {
        value /= 1024;
        unit += 1;
    }
    return `${value.toFixed(unit === 0 ? 0 : 1)} ${units[unit]}`;
};

const Row = ({ label, value }: { label: string; value: React.ReactNode }) => (
    <Stack direction="row" spacing={2} justifyContent="space-between">
        <Typography variant="body2" color="text.secondary">
            {label}
        </Typography>
        <Typography variant="body2">{value ?? "-"}</Typography>
    </Stack>
);

/** Server and cache monitoring (read-only). */
export const MonitorPage = () => {
    const t = useTranslate();
    const server = useCustom<ServerInfo>({
        url: "monitor/server",
        method: "get",
    });
    const cache = useCustom<CacheInfo>({
        url: "monitor/cache",
        method: "get",
    });
    const serverData = server.result?.data;
    const cacheData = cache.result?.data;
    const disk = serverData?.disk;
    const diskPercent = disk?.total
        ? Math.round(((disk.total - disk.free) / disk.total) * 100)
        : 0;

    const refresh = () => {
        void server.query.refetch();
        void cache.query.refetch();
    };

    return (
        <RefineListView
            headerButtons={() => [
                <Button key="refresh" startIcon={<Refresh />} onClick={refresh}>
                    {t("buttons.refresh")}
                </Button>,
            ]}
        >
            <Grid container spacing={2}>
                <Grid item xs={12} md={6}>
                    <Paper>
                        <Stack spacing={2} sx={{ p: 2 }}>
                            <Typography variant="h6">
                                {t("monitor.server.title")}
                            </Typography>
                            <Row
                                label={t("monitor.server.hostname")}
                                value={serverData?.hostname}
                            />
                            <Row
                                label={t("monitor.server.platform")}
                                value={serverData?.platform}
                            />
                            <Row
                                label={t("monitor.server.python")}
                                value={serverData?.python}
                            />
                            <Row
                                label={t("monitor.server.cpuCount")}
                                value={serverData?.cpu_count}
                            />
                            <Row
                                label={t("monitor.server.loadAverage")}
                                value={serverData?.load_average?.join(", ")}
                            />
                            <Row
                                label={t("monitor.server.processMemory")}
                                value={
                                    serverData?.process_rss_mb !== undefined
                                        ? `${serverData.process_rss_mb} MB`
                                        : undefined
                                }
                            />
                            <Row
                                label={t("monitor.server.processUptime")}
                                value={serverData?.process_uptime_seconds}
                            />
                            <Stack spacing={0.5}>
                                <Row
                                    label={t("monitor.server.disk")}
                                    value={
                                        disk
                                            ? `${formatBytes(
                                                  disk.used
                                              )} / ${formatBytes(disk.total)}`
                                            : undefined
                                    }
                                />
                                <LinearProgress
                                    variant="determinate"
                                    value={diskPercent}
                                />
                            </Stack>
                        </Stack>
                    </Paper>
                </Grid>
                <Grid item xs={12} md={6}>
                    <Paper>
                        <Stack spacing={2} sx={{ p: 2 }}>
                            <Typography variant="h6">
                                {t("monitor.cache.title")}
                            </Typography>
                            {cacheData?.available ? (
                                <>
                                    <Row
                                        label={t("monitor.cache.version")}
                                        value={cacheData.redis_version}
                                    />
                                    <Row
                                        label={t("monitor.cache.uptime")}
                                        value={cacheData.uptime_seconds}
                                    />
                                    <Row
                                        label={t("monitor.cache.memory")}
                                        value={cacheData.used_memory_human}
                                    />
                                    <Row
                                        label={t("monitor.cache.clients")}
                                        value={cacheData.connected_clients}
                                    />
                                    <Row
                                        label={t("monitor.cache.ops")}
                                        value={cacheData.ops_per_second}
                                    />
                                    <Row
                                        label={t("monitor.cache.keys")}
                                        value={cacheData.keys}
                                    />
                                    <Row
                                        label={t("monitor.cache.hits")}
                                        value={cacheData.keyspace_hits}
                                    />
                                    <Row
                                        label={t("monitor.cache.misses")}
                                        value={cacheData.keyspace_misses}
                                    />
                                </>
                            ) : (
                                <Typography
                                    variant="body2"
                                    color="text.secondary"
                                >
                                    {t("monitor.cache.unavailable")}
                                </Typography>
                            )}
                        </Stack>
                    </Paper>
                </Grid>
            </Grid>
        </RefineListView>
    );
};
