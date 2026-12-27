import { useEffect, useMemo } from "react";
import { UseFormReturn } from "react-hook-form";
import { useSearchParams } from "react-router";

import { defaultValueOf } from "@/components/schema-form/registry";
import { Nullable, UiSchema } from "@/interfaces";
import { confirm } from "@/utils/confirm";
import {
    BaseKey,
    HttpError,
    useCustom,
    useGetToPath,
    useGo,
    useResourceParams,
    useTranslate,
    useWarnAboutChange,
} from "@refinedev/core";
import { useForm } from "@refinedev/react-hook-form";

// Side effect: registers the built-in field types, so defaultValueOf works
// even when this hook is used without rendering a SchemaForm first.
import "@/components/schema-form/field-types";

interface UseModuleFormHookResult {
    schema?: UiSchema;
    id?: BaseKey;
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
    const { resource } = useResourceParams();
    const go = useGo();
    const { warnWhen, setWarnWhen } = useWarnAboutChange();
    const { result: schemaData } = useCustom<UiSchema>({
        url: `schema/${resource?.name}`,
        method: "get",
        config: {
            query: { type: action },
        },
    });

    const schema = useMemo(() => {
        return Array.isArray(schemaData?.data?.fields)
            ? schemaData.data
            : undefined;
    }, [schemaData?.data]);

    const defaultValues = useMemo(() => {
        if (schema) {
            const values = schema.fields.reduce(
                (acc, field) => ({
                    ...acc,
                    [field.name]: defaultValueOf(field),
                }),
                {}
            );
            // Create links may preset fields via query params (e.g. the
            // menu tree's "add child" action passes ?parent_id=3).
            if (action === "create") {
                for (const field of schema.fields) {
                    const raw = searchParams.get(field.name);
                    if (raw === null) {
                        continue;
                    }
                    values[field.name] =
                        field.type === "number"
                            ? Number(raw)
                            : field.type === "switch"
                              ? raw === "true"
                              : raw;
                }
            }
            return values;
        }
        return {};
    }, [schema, action, searchParams]);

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
    const resourceName = resource?.name ?? "";
    const moduleTitle = t(`${resourceName}.title`, {
        defaultValue: resourceName,
    });
    // Fall back to "<generic action> <module>" when the module has no title key.
    const title = id
        ? t(`${resourceName}.actions.edit`, {
              defaultValue: `${t("actions.edit")} ${moduleTitle}`,
          })
        : t(`${resourceName}.actions.add`, {
              defaultValue: `${t("actions.create")} ${moduleTitle}`,
          });
    return {
        schema,
        id,
        onClose,
        methods,
        saveButtonProps,
        title,
    };
};
