import { useCallback, useEffect, useState } from "react";

import { RefineListView } from "@/components/refine-list-view";
import axiosInstance from "@/libs/axios";
import {
    Button,
    Chip,
    Divider,
    FormControlLabel,
    Paper,
    Stack,
    Switch,
    Tab,
    Tabs,
    Typography,
} from "@mui/material";
import { useTranslate } from "@refinedev/core";

interface NotificationRow {
    id: number;
    type: string;
    title: string;
    body: string;
    link?: string | null;
    read_at?: string | null;
    created_at?: string | null;
}

/** All notifications of the caller; text stays plain (no HTML rendering). */
export const NotificationPage = () => {
    const t = useTranslate();
    const [filter, setFilter] = useState<"all" | "unread">("all");
    const [rows, setRows] = useState<NotificationRow[]>([]);
    const [prefs, setPrefs] = useState<Record<string, boolean>>({
        "task.succeeded": true,
        "task.failed": true,
        "auth.password_changed": true,
    });

    const load = useCallback(async () => {
        const { data } = await axiosInstance.get("/notification", {
            params: {
                size: 50,
                unread: filter === "unread" ? true : undefined,
            },
        });
        setRows(data.items);
    }, [filter]);

    useEffect(() => {
        void load();
    }, [load]);

    useEffect(() => {
        const fetchPrefs = async () => {
            try {
                const { data } = await axiosInstance.get(
                    "/notification/preferences"
                );
                const next = { ...prefs };
                for (const item of data) {
                    next[item.event_type] = item.enabled;
                }
                setPrefs(next);
            } catch {
                // Defaults stay enabled.
            }
        };
        void fetchPrefs();
    }, []);

    const togglePref = async (eventType: string, enabled: boolean) => {
        setPrefs({ ...prefs, [eventType]: enabled });
        await axiosInstance.put("/notification/preferences", {
            items: [{ event_type: eventType, channel: "inapp", enabled }],
        });
    };

    const markAll = async () => {
        await axiosInstance.post("/notification/read_all");
        await load();
    };

    const markOne = async (id: number) => {
        await axiosInstance.post(`/notification/${id}/read`);
        await load();
    };

    const remove = async (id: number) => {
        await axiosInstance.delete(`/notification/${id}`);
        await load();
    };

    return (
        <RefineListView>
            <Paper sx={{ p: 2 }}>
                <Stack
                    direction="row"
                    justifyContent="space-between"
                    sx={{ mb: 1 }}
                >
                    <Tabs
                        value={filter}
                        onChange={(_, value) => setFilter(value)}
                    >
                        <Tab value="all" label={t("notification.all", "All")} />
                        <Tab
                            value="unread"
                            label={t("notification.unread", "Unread")}
                        />
                    </Tabs>
                    <Button onClick={() => void markAll()}>
                        {t("notification.markAll", "Mark all read")}
                    </Button>
                </Stack>
                <Divider />
                <Stack divider={<Divider />}>
                    {rows.length === 0 && (
                        <Typography color="text.secondary" sx={{ py: 2 }}>
                            {t("notification.empty", "Nothing here")}
                        </Typography>
                    )}
                    {rows.map((row) => (
                        <Stack key={row.id} spacing={0.5} sx={{ py: 1.5 }}>
                            <Stack
                                direction="row"
                                spacing={1}
                                alignItems="center"
                            >
                                <Typography variant="subtitle2">
                                    {row.title}
                                </Typography>
                                {!row.read_at && (
                                    <Chip
                                        size="small"
                                        color="primary"
                                        label={t("notification.new", "New")}
                                    />
                                )}
                            </Stack>
                            <Typography variant="body2" color="text.secondary">
                                {row.body}
                            </Typography>
                            <Stack direction="row" spacing={1}>
                                {!row.read_at && (
                                    <Button
                                        size="small"
                                        onClick={() => void markOne(row.id)}
                                    >
                                        {t(
                                            "notification.markRead",
                                            "Mark read"
                                        )}
                                    </Button>
                                )}
                                <Button
                                    size="small"
                                    color="error"
                                    onClick={() => void remove(row.id)}
                                >
                                    {t("buttons.delete", "Delete")}
                                </Button>
                            </Stack>
                        </Stack>
                    ))}
                </Stack>
            </Paper>
            <Paper sx={{ p: 2, mt: 2 }}>
                <Typography variant="subtitle2" gutterBottom>
                    {t("notification.preferences", "Notification preferences")}
                </Typography>
                {Object.entries(prefs).map(([eventType, enabled]) => (
                    <FormControlLabel
                        key={eventType}
                        control={
                            <Switch
                                checked={enabled}
                                onChange={(event) =>
                                    void togglePref(
                                        eventType,
                                        event.target.checked
                                    )
                                }
                            />
                        }
                        label={eventType}
                    />
                ))}
            </Paper>
        </RefineListView>
    );
};
