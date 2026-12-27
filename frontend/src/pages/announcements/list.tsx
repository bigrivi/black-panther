import { useCallback, useMemo, useState } from "react";
import {
    MaterialReactTable,
    MRT_ColumnDef,
    useMaterialReactTable,
} from "material-react-table";

import { DictLabel, Paper } from "@/components";
import {
    Drawer,
    DrawerContent,
    DrawerFooter,
} from "@/components/drawer";
import { RefineListView } from "@/components/refine-list-view";
import { defaultDataTimeFormat } from "@/constants";
import { IAnnouncement } from "@/interfaces";
import { Delete, Done, Edit } from "@mui/icons-material";
import {
    Box,
    Button,
    Chip,
    FormControlLabel,
    IconButton,
    MenuItem,
    Stack,
    Switch,
    TextField,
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

const blankForm = (): IAnnouncement => ({
    id: 0,
    title: "",
    body: "",
    pinned: false,
    scope_type: "all",
    scope_ids: [],
    read: true,
});

const parseIds = (text: string): number[] =>
    text
        .split(",")
        .map((part) => Number.parseInt(part.trim(), 10))
        .filter((value) => Number.isFinite(value) && value > 0);

/** Announcement inbox; admins manage the same list (RuoYi-style notices). */
export const AnnouncementList = () => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const invalidate = useInvalidate();
    const { data: canList } = useCan({
        resource: "announcement",
        action: "list",
    });
    const { data: canCreate } = useCan({
        resource: "announcement",
        action: "create",
    });
    const { data: canEdit } = useCan({
        resource: "announcement",
        action: "edit",
    });
    const { data: canDelete } = useCan({
        resource: "announcement",
        action: "delete",
    });
    const isAdmin = !!canList?.can;

    const [form, setForm] = useState<IAnnouncement | null>(null);
    const [isNew, setIsNew] = useState(false);
    const [scopeIdsText, setScopeIdsText] = useState("");

    const { result: announcements, query } = useCustom<IAnnouncement[]>({
        url: isAdmin ? "announcement" : "announcement/mine",
        method: "get",
        queryOptions: { enabled: canList !== undefined },
    });
    const { mutateAsync: mutate } = useCustomMutation();

    const refresh = useCallback(async () => {
        await query.refetch();
        void invalidate({ resource: "announcement", invalidates: ["list"] });
    }, [invalidate, query]);

    const notifyError = useCallback(
        (error: unknown, key: string) =>
            handleNotification?.({
                type: "error",
                message:
                    (error as HttpError)?.message ??
                    t("announcements.messages.failed"),
                key,
            }),
        [handleNotification, t]
    );

    const onRead = useCallback(
        async (row: IAnnouncement) => {
            try {
                await mutate({
                    url: `announcement/${row.id}/read`,
                    method: "post",
                    values: {},
                });
                await refresh();
            } catch (error) {
                notifyError(error, "announcement-read");
            }
        },
        [mutate, notifyError, refresh]
    );

    const onDelete = useCallback(
        async (row: IAnnouncement) => {
            try {
                await mutate({
                    url: `announcement/${row.id}`,
                    method: "delete",
                    values: {},
                });
                await refresh();
            } catch (error) {
                notifyError(error, "announcement-delete");
            }
        },
        [mutate, notifyError, refresh]
    );

    const openCreate = useCallback(() => {
        setIsNew(true);
        setForm(blankForm());
        setScopeIdsText("");
    }, []);

    const openEdit = useCallback((row: IAnnouncement) => {
        setIsNew(false);
        setForm({ ...row });
        setScopeIdsText((row.scope_ids ?? []).join(","));
    }, []);

    const onSave = useCallback(async () => {
        if (!form) {
            return;
        }
        const values = {
            title: form.title,
            body: form.body,
            pinned: !!form.pinned,
            scope_type: form.scope_type,
            scope_ids: form.scope_type === "all" ? [] : parseIds(scopeIdsText),
        };
        try {
            await mutate(
                isNew
                    ? { url: "announcement", method: "post", values }
                    : {
                          url: `announcement/${form.id}`,
                          method: "put",
                          values,
                      }
            );
            setForm(null);
            await refresh();
        } catch (error) {
            notifyError(error, "announcement-save");
        }
    }, [form, isNew, mutate, notifyError, refresh, scopeIdsText]);

    const columns = useMemo<MRT_ColumnDef<IAnnouncement>[]>(
        () => [
            {
                accessorKey: "pinned",
                header: t("announcements.fields.pinned"),
                size: 80,
                Cell: ({ row }) =>
                    row.original.pinned ? (
                        <Chip
                            size="small"
                            color="warning"
                            label={t("announcements.pinned")}
                        />
                    ) : (
                        "-"
                    ),
            },
            {
                accessorKey: "title",
                header: t("announcements.fields.title"),
                size: 260,
                Cell: ({ row }) => (
                    <Box sx={{ fontWeight: row.original.read ? 400 : 700 }}>
                        {row.original.title}
                    </Box>
                ),
            },
            {
                accessorKey: "scope_type",
                header: t("announcements.fields.scope"),
                size: 140,
                Cell: ({ row }) => (
                    <DictLabel
                        enumKey="SYS_ANNOUNCEMENT_SCOPE"
                        value={row.original.scope_type}
                        fallback={t(
                            `announcements.scope.${row.original.scope_type}`,
                            { defaultValue: row.original.scope_type }
                        )}
                    />
                ),
            },
            {
                accessorKey: "created_at",
                header: t("announcements.fields.createdAt"),
                size: 180,
                Cell: ({ row }) =>
                    row.original.created_at ? (
                        <DateField
                            value={row.original.created_at}
                            format={defaultDataTimeFormat}
                        />
                    ) : (
                        "-"
                    ),
            },
            {
                accessorKey: "actions",
                header: t("table.actions"),
                size: 150,
                Cell: ({ row }) => (
                    <Stack direction="row" alignItems="center">
                        {!row.original.read && (
                            <IconButton
                                title={t("announcements.actions.read")}
                                onClick={() => onRead(row.original)}
                            >
                                <Done fontSize="small" />
                            </IconButton>
                        )}
                        {canEdit?.can && (
                            <IconButton
                                title={t("buttons.edit")}
                                onClick={() => openEdit(row.original)}
                            >
                                <Edit fontSize="small" />
                            </IconButton>
                        )}
                        {canDelete?.can && (
                            <IconButton
                                title={t("buttons.delete")}
                                onClick={() => onDelete(row.original)}
                            >
                                <Delete fontSize="small" />
                            </IconButton>
                        )}
                    </Stack>
                ),
            },
        ],
        [canDelete?.can, canEdit?.can, onDelete, onRead, openEdit, t]
    );

    const table = useMaterialReactTable({
        columns,
        data: Array.isArray(announcements?.data)
            ? announcements.data
            : [],
        enableColumnFilters: false,
        enableSorting: false,
    });

    return (
        <>
            <RefineListView
                headerButtons={() => [
                    ...(canCreate?.can
                        ? [
                              <Button
                                  key="create"
                                  variant="contained"
                                  onClick={openCreate}
                              >
                                  {t("buttons.create")}
                              </Button>,
                          ]
                        : []),
                    <RefreshButton
                        key="refresh"
                        onClick={() => void refresh()}
                    />,
                ]}
            >
                <Paper>
                    <MaterialReactTable table={table} />
                </Paper>
            </RefineListView>

            <Drawer
                open={!!form}
                title={
                    isNew
                        ? t("announcements.createTitle")
                        : t("announcements.editTitle")
                }
                anchor="right"
                onClose={() => setForm(null)}
                slotProps={{
                    paper: { sx: { width: { sm: "100%", md: "616px" } } },
                }}
            >
                <DrawerContent>
                    <Stack spacing={2}>
                        <TextField
                            autoFocus
                            fullWidth
                            label={t("announcements.fields.title")}
                            value={form?.title ?? ""}
                            onChange={(event) =>
                                setForm((prev) =>
                                    prev
                                        ? { ...prev, title: event.target.value }
                                        : prev
                                )
                            }
                        />
                        <TextField
                            fullWidth
                            multiline
                            minRows={4}
                            label={t("announcements.fields.body")}
                            value={form?.body ?? ""}
                            onChange={(event) =>
                                setForm((prev) =>
                                    prev
                                        ? { ...prev, body: event.target.value }
                                        : prev
                                )
                            }
                        />
                        <TextField
                            select
                            fullWidth
                            label={t("announcements.fields.scope")}
                            value={form?.scope_type ?? "all"}
                            onChange={(event) =>
                                setForm((prev) =>
                                    prev
                                        ? {
                                              ...prev,
                                              scope_type: event.target.value,
                                          }
                                        : prev
                                )
                            }
                        >
                            {["all", "department", "users"].map((scope) => (
                                <MenuItem key={scope} value={scope}>
                                    {t(`announcements.scope.${scope}`)}
                                </MenuItem>
                            ))}
                        </TextField>
                        {form && form.scope_type !== "all" && (
                            <TextField
                                fullWidth
                                label={t("announcements.fields.scopeIds")}
                                helperText={t("announcements.scopeIdsHelp")}
                                value={scopeIdsText}
                                onChange={(event) =>
                                    setScopeIdsText(event.target.value)
                                }
                            />
                        )}
                        <FormControlLabel
                            control={
                                <Switch
                                    checked={!!form?.pinned}
                                    onChange={(_, checked) =>
                                        setForm((prev) =>
                                            prev
                                                ? { ...prev, pinned: checked }
                                                : prev
                                        )
                                    }
                                />
                            }
                            label={t("announcements.fields.pinned")}
                        />
                    </Stack>
                </DrawerContent>
                <DrawerFooter>
                    <Button onClick={() => setForm(null)}>
                        {t("buttons.cancel")}
                    </Button>
                    <Button variant="contained" onClick={onSave}>
                        {t("buttons.save")}
                    </Button>
                </DrawerFooter>
            </Drawer>
        </>
    );
};
