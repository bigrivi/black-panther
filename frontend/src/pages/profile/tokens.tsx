import { useCallback, useMemo, useState } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { Paper } from "@/components";
import { useTable } from "@/hooks";
import { IApiToken, IApiTokenCreated } from "@/interfaces";
import { confirm } from "@/utils/confirm";
import {
    Button,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    Stack,
    TextField,
    Typography,
} from "@mui/material";
import {
    HttpError,
    useCustomMutation,
    useHandleNotification,
    useInvalidate,
    useTranslate,
} from "@refinedev/core";

const TOKENS_URL = "user/me/tokens";
const tokenUrl = (id: number) => `${TOKENS_URL}/${id}`;

const formatDate = (value?: string | null) =>
    value ? new Date(value).toLocaleString() : "-";

/**
 * The caller's personal access tokens.
 *
 * The plaintext token is shown exactly once, in a dialog right after creation;
 * the list endpoint never returns it.
 */
export const ProfileTokens = () => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const invalidate = useInvalidate();

    const [createOpen, setCreateOpen] = useState(false);
    const [name, setName] = useState("");
    const [expiresAt, setExpiresAt] = useState("");
    const [createdToken, setCreatedToken] = useState<string | null>(null);

    const { mutateAsync: createToken, mutation: createTokenMutation } =
        useCustomMutation<
            IApiTokenCreated,
            HttpError,
            Record<string, unknown>
        >();
    const isCreating = createTokenMutation.isPending;
    const { mutateAsync: revokeToken } = useCustomMutation();

    const revoke = useCallback(
        async (id: number) => {
            if (
                !(await confirm({
                    confirmation: t("profile.tokens.revokeConfirm"),
                }))
            ) {
                return;
            }
            try {
                await revokeToken({
                    url: tokenUrl(id),
                    method: "delete",
                    values: {},
                });
                handleNotification?.({
                    type: "success",
                    message: t("profile.tokens.revoked"),
                    key: "token-revoke",
                });
                await invalidate({
                    resource: TOKENS_URL,
                    invalidates: ["list"],
                });
            } catch (error) {
                handleNotification?.({
                    type: "error",
                    message:
                        (error as HttpError)?.message ??
                        t("profile.tokens.revokeFailed"),
                    key: "token-revoke",
                });
            }
        },
        [handleNotification, invalidate, revokeToken, t]
    );

    const columns = useMemo<MRT_ColumnDef<IApiToken>[]>(
        () => [
            {
                accessorKey: "name",
                header: t("profile.tokens.fields.name"),
            },
            {
                accessorKey: "prefix",
                header: t("profile.tokens.fields.prefix"),
            },
            {
                accessorKey: "created_at",
                header: t("profile.tokens.fields.createdAt"),
                Cell: ({ cell }) => formatDate(cell.getValue<string>()),
            },
            {
                accessorKey: "expires_at",
                header: t("profile.tokens.fields.expiresAt"),
                Cell: ({ cell }) => formatDate(cell.getValue<string>()),
            },
            {
                accessorKey: "last_used_at",
                header: t("profile.tokens.fields.lastUsedAt"),
                Cell: ({ cell }) => formatDate(cell.getValue<string>()),
            },
            {
                id: "actions",
                header: t("profile.tokens.fields.actions"),
                Cell: ({ row }) => (
                    <Button
                        color="error"
                        size="small"
                        onClick={() => revoke(row.original.id)}
                    >
                        {t("profile.tokens.actions.revoke")}
                    </Button>
                ),
            },
        ],
        [revoke, t]
    );

    const table = useTable<IApiToken>({
        refineCoreProps: { resource: TOKENS_URL, pagination: { mode: "off" } },
        columns,
        enableColumnFilters: false,
        enableSorting: false,
        enablePagination: false,
        renderTopToolbarCustomActions: () => (
            <Button variant="contained" onClick={() => setCreateOpen(true)}>
                {t("profile.tokens.actions.create")}
            </Button>
        ),
    });

    const submitCreate = async () => {
        try {
            const response = await createToken({
                url: TOKENS_URL,
                method: "post",
                values: {
                    name,
                    expires_at: expiresAt
                        ? new Date(expiresAt).toISOString()
                        : null,
                },
            });
            setCreatedToken(response.data.token);
            setCreateOpen(false);
            setName("");
            setExpiresAt("");
            await invalidate({ resource: TOKENS_URL, invalidates: ["list"] });
        } catch (error) {
            handleNotification?.({
                type: "error",
                message:
                    (error as HttpError)?.message ??
                    t("profile.tokens.createFailed"),
                key: "token-create",
            });
        }
    };

    return (
        <Paper>
            <MaterialReactTable table={table} />

            <Dialog open={createOpen} onClose={() => setCreateOpen(false)}>
                <DialogTitle>{t("profile.tokens.createTitle")}</DialogTitle>
                <DialogContent>
                    <Stack spacing={2} sx={{ mt: 1, minWidth: 360 }}>
                        <TextField
                            label={t("profile.tokens.fields.name")}
                            value={name}
                            onChange={(event) => setName(event.target.value)}
                            fullWidth
                        />
                        <TextField
                            label={t("profile.tokens.fields.expiresAt")}
                            type="datetime-local"
                            value={expiresAt}
                            onChange={(event) =>
                                setExpiresAt(event.target.value)
                            }
                            InputLabelProps={{ shrink: true }}
                            fullWidth
                        />
                    </Stack>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setCreateOpen(false)}>
                        {t("profile.tokens.actions.cancel")}
                    </Button>
                    <Button
                        variant="contained"
                        onClick={submitCreate}
                        disabled={isCreating || !name.trim()}
                    >
                        {t("profile.tokens.actions.create")}
                    </Button>
                </DialogActions>
            </Dialog>

            <Dialog
                open={createdToken !== null}
                onClose={() => setCreatedToken(null)}
                maxWidth="md"
                fullWidth
            >
                <DialogTitle>{t("profile.tokens.createdTitle")}</DialogTitle>
                <DialogContent>
                    <Typography variant="body2" sx={{ mb: 2 }}>
                        {t("profile.tokens.createdHint")}
                    </Typography>
                    <Typography
                        variant="body2"
                        sx={{ wordBreak: "break-all", fontFamily: "monospace" }}
                    >
                        {createdToken}
                    </Typography>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setCreatedToken(null)}>
                        {t("profile.tokens.actions.done")}
                    </Button>
                </DialogActions>
            </Dialog>
        </Paper>
    );
};
