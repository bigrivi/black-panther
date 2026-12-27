import { PasswordElement } from "react-hook-form-mui";

import { Form, FormItem } from "@/components";
import { Button, Stack } from "@mui/material";
import {
    HttpError,
    useCustomMutation,
    useHandleNotification,
    useTranslate,
} from "@refinedev/core";
import { useForm } from "@refinedev/react-hook-form";

type PasswordForm = {
    old_pwd: string;
    new_pwd: string;
    confirm_password: string;
};

/** Self-service password change; no `user:update_password` permission needed. */
export const ProfilePassword = () => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const { refineCore, ...methods } = useForm<PasswordForm>({
        defaultValues: { old_pwd: "", new_pwd: "", confirm_password: "" },
    });
    const { mutateAsync: resetPassword, mutation } = useCustomMutation<
        { id: number },
        HttpError,
        { old_pwd: string; new_pwd: string }
    >();
    const isLoading = mutation.isPending;

    const onSubmit = async (values: PasswordForm) => {
        try {
            await resetPassword({
                url: "user/reset_password",
                method: "post",
                values: { old_pwd: values.old_pwd, new_pwd: values.new_pwd },
            });
            handleNotification?.({
                type: "success",
                message: t("profile.messages.passwordChanged"),
                key: "profile-password",
            });
            methods.reset();
        } catch (error) {
            handleNotification?.({
                type: "error",
                message:
                    (error as HttpError)?.message ??
                    t("profile.messages.passwordFailed"),
                key: "profile-password",
            });
        }
    };

    return (
        <Form
            formContext={methods}
            onSuccess={onSubmit}
            FormProps={{ style: { maxWidth: 480 } }}
        >
            <FormItem
                label={t("profile.fields.oldPassword")}
                required
                htmlFor="old_pwd"
            >
                <PasswordElement
                    name="old_pwd"
                    id="old_pwd"
                    autoComplete="current-password"
                />
            </FormItem>
            <FormItem
                label={t("profile.fields.newPassword")}
                required
                htmlFor="new_pwd"
            >
                <PasswordElement
                    name="new_pwd"
                    id="new_pwd"
                    autoComplete="new-password"
                />
            </FormItem>
            <FormItem
                label={t("profile.fields.confirmPassword")}
                required
                htmlFor="confirm_password"
                rules={{
                    validate: (value) =>
                        methods.watch("new_pwd") === value ||
                        t("users.errors.passwordMismatched"),
                }}
            >
                <PasswordElement
                    name="confirm_password"
                    id="confirm_password"
                    autoComplete="new-password"
                />
            </FormItem>
            <Button type="submit" variant="contained" loading={isLoading}>
                {t("buttons.save")}
            </Button>
        </Form>
    );
};
