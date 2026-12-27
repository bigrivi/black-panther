import { FC } from "react";
import {
    SelectElement,
    SwitchElement,
    TextareaAutosizeElement,
    TextFieldElement,
} from "react-hook-form-mui";

import { Form, FormItem } from "@/components";
import { ChangeHistoryButton } from "@/components/change-history";
import { Drawer, DrawerContent, DrawerFooter } from "@/components/drawer";
import { useEditForm } from "@/hooks";
import { IRole, Nullable } from "@/interfaces";
import { Button, Stack } from "@mui/material";
import { BaseKey, HttpError, useTranslate } from "@refinedev/core";

type Props = {
    id?: BaseKey;
    action: "create" | "edit";
};

export const RoleDrawerForm: FC<Props> = ({ action }) => {
    const t = useTranslate();
    const {
        refineCore: { onFinish, id },
        saveButtonProps,
        close,
        ...methods
    } = useEditForm<IRole, HttpError, Nullable<IRole>>({
        action,
        defaultValues: {
            code: "",
            name: "",
            description: "",
            valid_state: true,
            data_scope: 4,
        },
    });

    return (
        <Drawer
            slotProps={{
                paper: { sx: { width: { sm: "100%", md: "616px" } } },
            }}
            open={true}
            title={id ? t("roles.actions.edit") : t("roles.actions.add")}
            anchor="right"
            onClose={close}
        >
            <DrawerContent>
                <Form
                    formContext={methods}
                    onSuccess={(data) => {
                        onFinish(data);
                    }}
                >
                    <FormItem
                        label={t("roles.fields.name")}
                        required
                        htmlFor="name"
                    >
                        <TextFieldElement name="name" id="name" />
                    </FormItem>

                    <FormItem
                        label={t("roles.fields.code")}
                        required
                        htmlFor="code"
                    >
                        <TextFieldElement name="code" id="code" />
                    </FormItem>
                    <FormItem
                        label={t("roles.fields.description")}
                        htmlFor="description"
                    >
                        <TextareaAutosizeElement
                            name="description"
                            hiddenLabel
                            maxRows={3}
                            id="description"
                        />
                    </FormItem>
                    <FormItem
                        label={t("roles.fields.data_scope")}
                        htmlFor="data_scope"
                    >
                        <SelectElement
                            name="data_scope"
                            id="data_scope"
                            type="number"
                            options={[
                                { id: 1, label: t("roles.dataScope.all") },
                                {
                                    id: 2,
                                    label: t(
                                        "roles.dataScope.department_and_below"
                                    ),
                                },
                                {
                                    id: 3,
                                    label: t("roles.dataScope.department"),
                                },
                                { id: 4, label: t("roles.dataScope.self") },
                            ]}
                        />
                    </FormItem>
                    <FormItem label={t("fields.status.label")}>
                        <SwitchElement
                            label={t("fields.status.true")}
                            name={`valid_state`}
                        />
                    </FormItem>
                </Form>
            </DrawerContent>
            <DrawerFooter>
                <Stack direction="row">
                    {action === "edit" && <ChangeHistoryButton />}
                    <Button onClick={close}>{t("buttons.cancel")}</Button>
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
