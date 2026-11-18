import { Nullable, UiField, UiSchema } from "@/interfaces";
import { confirm } from "@/utils/confirm";
import {
    HttpError,
    useCustom,
    useGetToPath,
    useGo,
    useResource,
    useTranslate,
    useWarnAboutChange,
} from "@refinedev/core";
import { useForm } from "@refinedev/react-hook-form";
import { useEffect, useMemo } from "react";
import { UseFormReturn } from "react-hook-form";
import { useSearchParams } from "react-router";

/** Fallback defaults for a field whose schema declares no explicit default. */
const typeDefaultMap: Record<string, unknown> = {
    text: "",
    textarea: "",
    password: "",
    switch: false,
    checkbox: false,
    listTable: [],
    referenceArray: [],
};

const defaultValueOf = (field: UiField) => {
    if (field.default !== undefined && field.default !== null) {
        return field.default;
    }
    return typeDefaultMap[field.type ?? ""] ?? null;
};

interface UseModuleFormHookResult {
    schema?: UiSchema;
    onClose: () => void;
    methods: UseFormReturn;
    title: string;
    saveButtonProps: {
        disabled: boolean;
        onClick: (e: React.BaseSyntheticEvent) => void;
    };
}
export const useModuleForm = (
    action: "create" | "edit"
): UseModuleFormHookResult => {
    const t = useTranslate();
    const getToPath = useGetToPath();
    const [searchParams] = useSearchParams();
    const { resource } = useResource();
    const go = useGo();
    const { warnWhen, setWarnWhen } = useWarnAboutChange();
    const { data: schemaData } = useCustom<UiSchema>({
        url: `schema/${resource?.name}`,
        method: "get",
        config: {
            query: { type: action },
        },
    });

    const schema = useMemo(() => {
        return schemaData?.data;
    }, [schemaData]);

    const defaultValues = useMemo(() => {
        if (schema) {
            return schema.fields.reduce(
                (acc, field) => ({
                    ...acc,
                    [field.name]: defaultValueOf(field),
                }),
                {}
            );
        }
        return {};
    }, [schema]);

    const {
        refineCore: { id },
        saveButtonProps,
        ...methods
    } = useForm<any, HttpError, Nullable<any>>({
        defaultValues: defaultValues,
        refineCoreProps: {
            action,
            redirect: "list",
            onMutationSuccess: () => {
                back();
            },
        },
    });

    useEffect(() => {
        if (action == "create" && Object.keys(defaultValues).length) {
            methods.reset(defaultValues);
        }
    }, [defaultValues, action]);

    const back = () => {
        go({
            to:
                searchParams.get("to") ??
                getToPath({
                    action: "list",
                }) ??
                "",
            query: {
                to: undefined,
            },
            options: {
                keepQuery: true,
            },
            type: "replace",
        });
    };

    const onClose = async () => {
        if (warnWhen) {
            const warnWhenConfirm = await confirm({
                confirmation: t(
                    "warnWhenUnsavedChanges",
                    "Are you sure you want to leave? You have unsaved changes."
                ),
            });

            if (warnWhenConfirm) {
                setWarnWhen(false);
            } else {
                return;
            }
        }
        back();
    };
    const title = id
        ? t(`${resource?.name}.actions.edit`)
        : t(`${resource?.name}.actions.add`);
    return {
        schema,
        onClose,
        methods,
        saveButtonProps,
        title,
    };
};
