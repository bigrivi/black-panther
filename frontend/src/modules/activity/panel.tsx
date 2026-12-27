import { useCallback, useEffect, useRef, useState } from "react";

import axiosInstance from "@/libs/axios";
import {
    Box,
    Button,
    Divider,
    Link,
    List,
    ListItemButton,
    ListItemText,
    Stack,
    TextField,
    ToggleButton,
    ToggleButtonGroup,
    Typography,
} from "@mui/material";
import { useTranslate } from "@refinedev/core";

interface Change {
    field: string;
    label: string;
    old?: unknown;
    new?: unknown;
    redacted?: boolean;
}

interface Entry {
    kind: "change" | "comment";
    id: string;
    author?: string | null;
    actor?: string | null;
    body?: string;
    changes?: Change[];
    created_at?: string | null;
    deleted?: boolean;
    comment_id?: number;
    can_edit?: boolean;
    can_delete?: boolean;
}

interface Mentionable {
    id: number;
    name: string;
}

type Kind = "all" | "changes" | "comments";

const PAGE_SIZE = 20;

/** Timeline of audit changes and comments; plain text only. */
export const ActivityPanel = ({
    module,
    id,
}: {
    module: string;
    id: number | string;
}) => {
    const t = useTranslate();
    const [entries, setEntries] = useState<Entry[]>([]);
    const [kind, setKind] = useState<Kind>("all");
    const [cursor, setCursor] = useState<string | null>(null);
    const [body, setBody] = useState("");
    const [mentions, setMentions] = useState<number[]>([]);
    const [suggestions, setSuggestions] = useState<Mentionable[]>([]);
    const [attachments, setAttachments] = useState<
        { id: number; name: string }[]
    >([]);
    const [editing, setEditing] = useState<{ id: number; body: string } | null>(
        null
    );
    const [busy, setBusy] = useState(false);
    const fileInput = useRef<HTMLInputElement>(null);

    const load = useCallback(
        async (next: string | null) => {
            const params: Record<string, string | number> = {
                type: kind,
                limit: PAGE_SIZE,
            };
            if (next) params.cursor = next;
            const { data } = await axiosInstance.get(
                `/activity/${module}/${id}`,
                { params }
            );
            setEntries((previous) =>
                next ? [...previous, ...data.items] : data.items
            );
            setCursor(data.next_cursor);
        },
        [module, id, kind]
    );

    useEffect(() => {
        void load(null);
    }, [load]);

    const query = /@([\w.-]*)$/.exec(body)?.[1];
    useEffect(() => {
        if (!query) {
            setSuggestions([]);
            return;
        }
        const timer = window.setTimeout(async () => {
            try {
                const { data } = await axiosInstance.get(
                    `/activity/${module}/${id}/mentionable`,
                    { params: { q: query } }
                );
                setSuggestions(data);
            } catch {
                setSuggestions([]);
            }
        }, 150);
        return () => window.clearTimeout(timer);
    }, [query, module, id]);

    const pickMention = (user: Mentionable) => {
        setBody(body.replace(/@([\w.-]*)$/, `@${user.name} `));
        setMentions([...mentions, user.id]);
        setSuggestions([]);
    };

    const upload = async (file: File) => {
        const form = new FormData();
        form.append("file", file);
        const { data } = await axiosInstance.post(
            "/attachment_file/upload",
            form
        );
        setAttachments([...attachments, { id: data.id, name: data.name }]);
    };

    const post = async () => {
        if (!body.trim()) return;
        setBusy(true);
        try {
            await axiosInstance.post(`/activity/${module}/${id}/comments`, {
                body,
                mentions,
                attachment_ids: attachments.map((item) => item.id),
            });
            setBody("");
            setMentions([]);
            setAttachments([]);
            await load(null);
        } finally {
            setBusy(false);
        }
    };

    const saveEdit = async () => {
        if (!editing) return;
        await axiosInstance.put(`/activity/comments/${editing.id}`, {
            body: editing.body,
        });
        setEditing(null);
        await load(null);
    };

    const remove = async (commentId: number) => {
        await axiosInstance.delete(`/activity/comments/${commentId}`);
        await load(null);
    };

    return (
        <Box sx={{ pt: 1 }}>
            <ToggleButtonGroup
                size="small"
                value={kind}
                exclusive
                onChange={(_event, value: Kind | null) =>
                    value && setKind(value)
                }
                sx={{ mb: 1 }}
            >
                <ToggleButton value="all">
                    {t("activity.all", "All")}
                </ToggleButton>
                <ToggleButton value="changes">
                    {t("activity.changes", "Changes")}
                </ToggleButton>
                <ToggleButton value="comments">
                    {t("activity.comments", "Comments")}
                </ToggleButton>
            </ToggleButtonGroup>
            <Stack
                spacing={1.5}
                sx={{ maxHeight: 360, overflow: "auto", mb: 2 }}
            >
                {entries.length === 0 && (
                    <Typography color="text.secondary" variant="body2">
                        {t("activity.empty", "No activity yet")}
                    </Typography>
                )}
                {entries.map((entry) =>
                    entry.kind === "comment" ? (
                        <Box key={entry.id}>
                            <Typography
                                variant="caption"
                                color="text.secondary"
                            >
                                {entry.author} · {entry.created_at}
                            </Typography>
                            {editing && entry.comment_id === editing.id ? (
                                <Stack spacing={1}>
                                    <TextField
                                        multiline
                                        minRows={2}
                                        value={editing.body}
                                        onChange={(event) =>
                                            setEditing(
                                                (current) =>
                                                    current && {
                                                        ...current,
                                                        body: event.target
                                                            .value,
                                                    }
                                            )
                                        }
                                    />
                                    <Stack direction="row" spacing={1}>
                                        <Button
                                            size="small"
                                            onClick={() => void saveEdit()}
                                        >
                                            {t("activity.save", "Save")}
                                        </Button>
                                        <Button
                                            size="small"
                                            onClick={() => setEditing(null)}
                                        >
                                            {t("activity.cancel", "Cancel")}
                                        </Button>
                                    </Stack>
                                </Stack>
                            ) : (
                                <Typography
                                    variant="body2"
                                    sx={{ whiteSpace: "pre-wrap" }}
                                >
                                    {entry.deleted
                                        ? t(
                                              "activity.commentDeleted",
                                              "This comment was deleted"
                                          )
                                        : entry.body}
                                </Typography>
                            )}
                            {!entry.deleted &&
                                (entry.can_edit || entry.can_delete) && (
                                    <Stack direction="row" spacing={1}>
                                        {entry.can_edit && (
                                            <Link
                                                component="button"
                                                variant="caption"
                                                onClick={() =>
                                                    entry.comment_id &&
                                                    setEditing({
                                                        id: entry.comment_id,
                                                        body: entry.body ?? "",
                                                    })
                                                }
                                            >
                                                {t("activity.edit", "Edit")}
                                            </Link>
                                        )}
                                        {entry.can_delete && (
                                            <Link
                                                component="button"
                                                variant="caption"
                                                onClick={() =>
                                                    entry.comment_id &&
                                                    void remove(
                                                        entry.comment_id
                                                    )
                                                }
                                            >
                                                {t("activity.delete", "Delete")}
                                            </Link>
                                        )}
                                    </Stack>
                                )}
                        </Box>
                    ) : (
                        <Box key={entry.id}>
                            <Typography
                                variant="caption"
                                color="text.secondary"
                            >
                                {entry.actor ?? t("activity.system", "System")}{" "}
                                · {entry.created_at}
                            </Typography>
                            {(entry.changes ?? []).map((change) => (
                                <Typography
                                    key={change.field}
                                    variant="body2"
                                    color={
                                        change.redacted
                                            ? "text.secondary"
                                            : "text.primary"
                                    }
                                >
                                    {change.label}:{" "}
                                    {change.redacted
                                        ? t("activity.changed", "changed")
                                        : `${String(
                                              change.old ?? "-"
                                          )} → ${String(change.new ?? "-")}`}
                                </Typography>
                            ))}
                        </Box>
                    )
                )}
                {cursor && (
                    <Button size="small" onClick={() => void load(cursor)}>
                        {t("activity.loadMore", "Load more")}
                    </Button>
                )}
            </Stack>
            <Divider />
            <Stack spacing={1} sx={{ pt: 1 }}>
                <TextField
                    multiline
                    minRows={2}
                    value={body}
                    onChange={(event) => setBody(event.target.value)}
                    placeholder={t(
                        "activity.placeholder",
                        "Write a comment (plain text)"
                    )}
                />
                {suggestions.length > 0 && (
                    <List dense sx={{ maxHeight: 160, overflow: "auto" }}>
                        {suggestions.map((user) => (
                            <ListItemButton
                                key={user.id}
                                onClick={() => pickMention(user)}
                            >
                                <ListItemText primary={user.name} />
                            </ListItemButton>
                        ))}
                    </List>
                )}
                {attachments.length > 0 && (
                    <Typography variant="caption" color="text.secondary">
                        {attachments.map((item) => item.name).join(", ")}
                    </Typography>
                )}
                <Stack direction="row" spacing={1} alignItems="center">
                    <Button
                        variant="contained"
                        disabled={busy || !body.trim()}
                        onClick={() => void post()}
                    >
                        {t("activity.comment", "Comment")}
                    </Button>
                    <Button
                        size="small"
                        onClick={() => fileInput.current?.click()}
                    >
                        {t("activity.attach", "Attach file")}
                    </Button>
                    <input
                        ref={fileInput}
                        type="file"
                        hidden
                        onChange={(event) => {
                            const file = event.target.files?.[0];
                            if (file) void upload(file);
                            event.target.value = "";
                        }}
                    />
                </Stack>
            </Stack>
        </Box>
    );
};
