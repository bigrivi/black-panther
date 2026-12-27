import { FC } from "react";

import { SchemaForm } from "@/components";
import { ChangeHistoryButton } from "@/components/change-history";
import { getModuleOverride } from "@/components/crud/overrides";
import { Drawer, DrawerContent, DrawerFooter } from "@/components/drawer";
import { ExtensionSlot } from "@/components/extension-points";
import { Button, Stack } from "@mui/material";
import { BaseKey, useResourceParams, useTranslate } from "@refinedev/core";

import { useModuleForm } from "../../hooks/useModuleForm";

type Props = {
    id?: BaseKey;
    action: "create" | "edit";
};

export const CrudDrawerForm: FC<Props> = ({ action }) => {
    const t = useTranslate();
    const { resource } = useResourceParams();
    const { id, onClose, methods, saveButtonProps, schema, title } =
        useModuleForm(action);
    const panelsEnabled =
        getModuleOverride(resource?.name)?.extensions?.panels !== false;

    return (
        <Drawer
            slotProps={{
                paper: { sx: { width: { sm: "100%", md: "616px" } } },
            }}
            open
            title={title}
            anchor="right"
            onClose={onClose}
        >
            <DrawerContent>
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
            </DrawerContent>
            <DrawerFooter>
                <Stack direction="row">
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
            </DrawerFooter>
        </Drawer>
    );
};
