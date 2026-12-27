import { useState } from "react";
import { useParams } from "react-router";

import { Drawer, DrawerContent } from "@/components/drawer";
import { IAuditLog } from "@/interfaces";
import { Box, Button, Divider, Stack, Typography } from "@mui/material";
import { useCan, useList, useResourceParams, useTranslate } from "@refinedev/core";
import { DateField } from "@refinedev/mui";

import { fieldLabel, formatAuditValue } from "./display";

/** "Change history" button for the edit page of one record. */
export const ChangeHistoryButton = () => {
    const t = useTranslate();
    const { id } = useParams();
    const { resource } = useResourceParams();
    const [open, setOpen] = useState(false);
    const { data: canRead } = useCan({ resource: "audit_log", action: "list" });

    const entity = resource?.name ?? "";
    const { result: data, query } = useList<IAuditLog>({
        resource: "audit_log",
        filters: [
            { field: "entity", operator: "eq", value: entity },
            { field: "entity_id", operator: "eq", value: id },
        ],
        sorters: [{ field: "created_at", order: "desc" }],
        pagination: { mode: "off" },
        queryOptions: { enabled: open && !!id },
    });

    if (!id || !canRead?.can) {
        return null;
    }

    return (
        <>
            <Button onClick={() => setOpen(true)}>
                {t("audit.history.button")}
            </Button>
            <Drawer
                open={open}
                title={t("audit.history.title")}
                anchor="right"
                onClose={() => setOpen(false)}
                slotProps={{
                    paper: { sx: { width: { sm: "100%", md: 616 } } },
                }}
            >
                <DrawerContent>
                    {query.isLoading && <Typography>{t("loading")}</Typography>}
                    {!query.isLoading && !data?.data.length && (
                        <Typography color="text.secondary">
                            {t("audit.history.empty")}
                        </Typography>
                    )}
                    <Stack spacing={2} divider={<Divider flexItem />}>
                        {data?.data.map((row) => (
                            <Box key={row.id}>
                                <Stack
                                    direction="row"
                                    spacing={1}
                                    alignItems="center"
                                    justifyContent="space-between"
                                >
                                    <Typography variant="subtitle2">
                                        {t(`audit.actions.${row.action}`, {
                                            defaultValue: row.action,
                                        })}
                                    </Typography>
                                    <Typography
                                        variant="caption"
                                        color="text.secondary"
                                    >
                                        <DateField
                                            value={row.created_at}
                                            format="YYYY-MM-DD HH:mm:ss"
                                        />
                                    </Typography>
                                </Stack>
                                <Typography
                                    variant="caption"
                                    color="text.secondary"
                                >
                                    {row.actor_name ??
                                        t(`audit.actors.${row.actor_type}`, {
                                            defaultValue: row.actor_type,
                                        })}
                                </Typography>
                                <Stack spacing={0.5} sx={{ mt: 1 }}>
                                    {(row.changes ?? []).map((change) => (
                                        <Typography
                                            key={change.field}
                                            variant="body2"
                                            sx={{ wordBreak: "break-all" }}
                                        >
                                            {fieldLabel(
                                                t,
                                                entity,
                                                change.field
                                            )}
                                            : {formatAuditValue(change.old)} →{" "}
                                            {formatAuditValue(change.new)}
                                        </Typography>
                                    ))}
                                </Stack>
                            </Box>
                        ))}
                    </Stack>
                </DrawerContent>
            </Drawer>
        </>
    );
};
