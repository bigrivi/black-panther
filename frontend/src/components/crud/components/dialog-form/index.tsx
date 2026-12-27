import { FC } from "react";

import { SchemaForm } from "@/components";
import { ChangeHistoryButton } from "@/components/change-history";
import { getModuleOverride } from "@/components/crud/overrides";
import { ExtensionSlot } from "@/components/extension-points";
import CloseIcon from "@mui/icons-material/Close";
import {
    Button,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    IconButton,
    Stack,
} from "@mui/material";
import { BaseKey, useResourceParams, useTranslate } from "@refinedev/core";

import { useModuleForm } from "../../hooks/useModuleForm";

type Props = {
    id?: BaseKey;
    action: "create" | "edit";
};

export const CrudDialogForm: FC<Props> = ({ action }) => {
    const t = useTranslate();
    const { resource } = useResourceParams();
    const { id, onClose, methods, saveButtonProps, schema, title } =
        useModuleForm(action);
    const panelsEnabled =
        getModuleOverride(resource?.name)?.extensions?.panels !== false;

    return (
        <Dialog
            open={true}
            onClose={onClose}
            slotProps={{ paper: { sx: { minWidth: 700 } } }}
        >
            <DialogTitle>
                <Stack direction="row" gap={1} alignItems="center">
                    {title}
                </Stack>
            </DialogTitle>
            <IconButton
                aria-label="close"
                onClick={onClose}
                sx={(theme) => ({
                    position: "absolute",
                    right: 8,
                    top: 8,
                    color: theme.palette.grey[500],
                })}
            >
                <CloseIcon />
            </IconButton>
            <DialogContent dividers>
                {schema && <SchemaForm schema={schema} formContext={methods} />}
                {action === "edit" &&
                    id !== undefined &&
                    panelsEnabled && (
                        <ExtensionSlot
                            name="record.panels"
                            module={resource?.name ?? ""}
                            id={id}
                        />
                    )}
            </DialogContent>
            <DialogActions>
                <Stack direction="row" spacing={1}>
                    {action === "edit" && <ChangeHistoryButton />}
                    <Button onClick={onClose}>{t("buttons.cancel")}</Button>
                    <Button
                        {...saveButtonProps}
                        variant="contained"
                        color="primary"
                        type="submit"
                    >
                        {t("buttons.save")}
                    </Button>
                </Stack>
            </DialogActions>
        </Dialog>
    );
};
