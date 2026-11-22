import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router";

import { API_URL, TOKEN_KEY } from "@/constants";
import axiosInstance from "@/libs/axios";
import NotificationsIcon from "@mui/icons-material/Notifications";
import {
    Badge,
    Box,
    Button,
    Divider,
    IconButton,
    ListItemText,
    Menu,
    MenuItem,
    Stack,
    Tooltip,
    Typography,
} from "@mui/material";
import { useTranslate } from "@refinedev/core";

export interface AppNotification {
    id: number;
    type: string;
    title: string;
    body: string;
    link?: string | null;
    read_at?: string | null;
    created_at?: string | null;
}

const POLL_MS = 30000;

/** Header bell; polling only (SSE is not part of this build). */
export const NotificationBell = () => {
    const t = useTranslate();
    const navigate = useNavigate();
    const [count, setCount] = useState(0);
    const [items, setItems] = useState<AppNotification[]>([]);
    const [anchor, setAnchor] = useState<HTMLElement | null>(null);

    const load = useCallback(async () => {
        try {
            const [counter, listed] = await Promise.all([
                axiosInstance.get("/notification/unread_count"),
                axiosInstance.get("/notification", {
                    params: { unread: true, size: 5 },
                }),
            ]);
            setCount(counter.data.data.unread);
            setItems(listed.data.data.items);
        } catch {
            // A disabled module or a signed-out tab: keep the bell quiet.
        }
    }, []);

    useEffect(() => {
        void load();
        // Polling is the fallback when the stream is unavailable.
        const timer = window.setInterval(() => void load(), POLL_MS);
        const controller = new AbortController();
        let stopped = false;
        let retry = 1000;
        const connect = async () => {
            while (!stopped) {
                try {
                    const response = await fetch(`${API_URL}/notification/stream`, {
                        headers: {
                            Authorization: `Bearer ${localStorage.getItem(TOKEN_KEY) ?? ""}`,
                        },
                        signal: controller.signal,
                    });
                    if (!response.ok || !response.body) {
                        throw new Error("stream unavailable");
                    }
                    retry = 1000;
                    const reader = response.body.getReader();
                    const decoder = new TextDecoder();
                    let buffer = "";
                    for (;;) {
                        const { value, done } = await reader.read();
                        if (done || stopped) break;
                        buffer += decoder.decode(value, { stream: true });
                        const events = buffer.split("\n\n");
                        buffer = events.pop() ?? "";
                        if (events.some((event) => event.startsWith("data:"))) {
                            void load();
                        }
                    }
                } catch {
                    if (stopped) return;
                    await new Promise((resolve) => setTimeout(resolve, retry));
                    retry = Math.min(retry * 2, 30000);
                }
            }
        };
        void connect();
        return () => {
            stopped = true;
            controller.abort();
            window.clearInterval(timer);
        };
    }, [load]);

    const open = async (item: AppNotification) => {
        if (!item.read_at) {
            await axiosInstance.post(`/notification/${item.id}/read`);
        }
        setAnchor(null);
        if (item.link) {
            navigate(item.link);
        }
        await load();
    };

    return (
        <>
            <Tooltip title={t("notification.title", "Notifications")}>
                <IconButton
                    aria-label={t("notification.title", "Notifications")}
                    onClick={(event) => {
                        setAnchor(event.currentTarget);
                        void load();
                    }}
                >
                    <Badge badgeContent={count} color="error">
                        <NotificationsIcon />
                    </Badge>
                </IconButton>
            </Tooltip>
            <Menu
                anchorEl={anchor}
                open={!!anchor}
                onClose={() => setAnchor(null)}
                slotProps={{ paper: { sx: { width: 360, maxHeight: 480 } } }}
            >
                <Box sx={{ px: 2, py: 1 }}>
                    <Stack direction="row" justifyContent="space-between">
                        <Typography variant="subtitle2">
                            {t("notification.title", "Notifications")}
                        </Typography>
                        <Button
                            size="small"
                            onClick={() => {
                                navigate("/notifications");
                                setAnchor(null);
                            }}
                        >
                            {t("notification.all", "View all")}
                        </Button>
                    </Stack>
                </Box>
                <Divider />
                {items.length === 0 && (
                    <Box sx={{ px: 2, py: 2 }}>
                        <Typography variant="body2" color="text.secondary">
                            {t("notification.empty", "Nothing unread")}
                        </Typography>
                    </Box>
                )}
                {items.map((item) => (
                    <MenuItem key={item.id} onClick={() => void open(item)}>
                        <ListItemText
                            primary={item.title}
                            secondary={item.body}
                            slotProps={{
                                secondary: { noWrap: true },
                            }}
                        />
                    </MenuItem>
                ))}
            </Menu>
        </>
    );
};
