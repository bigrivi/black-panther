import { ChangeEvent, useEffect, useRef } from "react";
import { useForm } from "react-hook-form";
import { TextFieldElement } from "react-hook-form-mui";

import { Form, FormItem } from "@/components";
import { EnumSelectElement } from "@/components/form/elements";
import { refreshAvatars, useAvatarUrl } from "@/hooks";
import { IUser } from "@/interfaces";
import { Avatar, Button, Stack } from "@mui/material";
import {
    HttpError,
    useCan,
    useCustom,
    useCustomMutation,
    useHandleNotification,
    useTranslate,
} from "@refinedev/core";

type ProfileForm = {
    user_name: string;
    email: string;
    phone: string;
    gender_id?: number;
};

const toFormValues = (profile?: IUser): ProfileForm => ({
    user_name: profile?.user_name ?? "",
    email: profile?.email ?? "",
    phone: profile?.phone ?? "",
    gender_id: profile?.gender_id ?? undefined,
});

export const ProfileBasicInfo = () => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const avatarUrl = useAvatarUrl();
    const fileInput = useRef<HTMLInputElement>(null);

    const { result: data } = useCustom<IUser>({
        url: "user/profile",
        method: "get",
    });
    // Both actions are optional for a regular account: hide what it cannot use
    // instead of rendering a control that 403s.
    const { data: canListEnum } = useCan({ resource: "enum", action: "list" });
    const { data: canUpload } = useCan({
        resource: "attachment_file",
        action: "upload",
    });
    const { mutateAsync: saveProfile, mutation: saveProfileMutation } =
        useCustomMutation<IUser, HttpError, Partial<IUser>>();
    const { mutateAsync: uploadAttachment, mutation: uploadMutation } =
        useCustomMutation<{ id: number }, HttpError, FormData>();
    const isSaving = saveProfileMutation.isPending;
    const isUploading = uploadMutation.isPending;

    const methods = useForm<ProfileForm>({
        defaultValues: toFormValues(data?.data),
    });
    const { reset } = methods;

    useEffect(() => {
        if (data?.data) {
            reset(toFormValues(data.data));
        }
    }, [data, reset]);

    const onSubmit = async (values: ProfileForm) => {
        try {
            await saveProfile({
                url: "user/profile",
                method: "put",
                values,
            });
            handleNotification?.({
                type: "success",
                message: t("profile.messages.saved"),
                key: "profile-basic",
            });
        } catch (error) {
            handleNotification?.({
                type: "error",
                message:
                    (error as HttpError)?.message ??
                    t("profile.messages.saveFailed"),
                key: "profile-basic",
            });
        }
    };

    const onPickAvatar = async (event: ChangeEvent<HTMLInputElement>) => {
        const file = event.target.files?.[0];
        event.target.value = "";
        if (!file) {
            return;
        }
        const body = new FormData();
        body.append("file", file);
        try {
            const created = await uploadAttachment({
                url: "attachment_file/upload",
                method: "post",
                values: body,
            });
            await saveProfile({
                url: "user/profile",
                method: "put",
                values: { avatar_id: created.data.id },
            });
            refreshAvatars();
            handleNotification?.({
                type: "success",
                message: t("profile.messages.avatarSaved"),
                key: "profile-avatar",
            });
        } catch (error) {
            handleNotification?.({
                type: "error",
                message:
                    (error as HttpError)?.message ??
                    t("profile.messages.saveFailed"),
                key: "profile-avatar",
            });
        }
    };

    return (
        <Stack spacing={3}>
            <Stack direction="row" spacing={2} alignItems="center">
                <Avatar
                    src={avatarUrl ?? undefined}
                    alt={data?.data?.user_name}
                    sx={{ width: 72, height: 72 }}
                >
                    {data?.data?.user_name?.[0]}
                </Avatar>
                {canUpload?.can && (
                    <Button
                        variant="outlined"
                        disabled={isUploading}
                        onClick={() => fileInput.current?.click()}
                    >
                        {t("profile.actions.uploadAvatar")}
                    </Button>
                )}
                <input
                    ref={fileInput}
                    type="file"
                    accept="image/*"
                    hidden
                    onChange={onPickAvatar}
                />
            </Stack>

            <Form
                formContext={methods}
                onSuccess={onSubmit}
                FormProps={{ style: { maxWidth: 480 } }}
            >
                <FormItem
                    label={t("profile.fields.userName")}
                    required
                    htmlFor="user_name"
                >
                    <TextFieldElement name="user_name" id="user_name" />
                </FormItem>
                <FormItem label={t("profile.fields.email")} htmlFor="email">
                    <TextFieldElement type="email" name="email" id="email" />
                </FormItem>
                <FormItem label={t("profile.fields.phone")} htmlFor="phone">
                    <TextFieldElement name="phone" id="phone" />
                </FormItem>
                {canListEnum?.can && (
                    <FormItem label={t("profile.fields.gender")}>
                        <EnumSelectElement<ProfileForm>
                            enumKey="SYS_USER_GENDER"
                            name="gender_id"
                        />
                    </FormItem>
                )}
                <Button
                    type="submit"
                    variant="contained"
                    loading={isSaving}
                    sx={{ alignSelf: "flex-start" }}
                >
                    {t("buttons.save")}
                </Button>
            </Form>
        </Stack>
    );
};
