import { ReactNode, useEffect, useMemo } from "react";
import { useFormContext, UseFormReturn, useWatch } from "react-hook-form";

import { UiField, UiSchema } from "@/interfaces";
import { useTranslate } from "@refinedev/core";

import { isFieldHidden } from "../crud/overrides";
import { Form, FormItem } from "../form";

import { fieldFactory } from "./field-factory";
import { labelOf } from "./registry";

interface SchemaFormProps {
    formContext?: UseFormReturn;
    schema: UiSchema;
}

const isVisible = (
    field: UiField,
    watched: unknown
): boolean => {
    const rule = field.visibleWhen;
    if (!rule) {
        return true;
    }
    if (rule.notEmpty) {
        return (
            watched !== undefined &&
            watched !== null &&
            watched !== "" &&
            !(Array.isArray(watched) && watched.length === 0)
        );
    }
    if (rule.in) {
        return rule.in.includes(watched as never);
    }
    return watched === rule.equals;
};

/** Conditional display (`visibleWhen`) plus cross-field `matches` validation. */
const FieldGate = ({
    field,
    children,
}: {
    field: UiField;
    children: ReactNode;
}) => {
    const t = useTranslate();
    const { register, getValues } = useFormContext();
    const watched = useWatch({ name: field.visibleWhen?.field ?? field.name });
    const target = field.validation?.matches;

    useEffect(() => {
        if (!target) {
            return;
        }
        register(field.name, {
            validate: (value: unknown) =>
                value === getValues(target) ||
                t("errors.matches", { defaultValue: "Values do not match" }),
        });
    }, [field.name, target, register, getValues, t]);

    if (!isVisible(field, watched)) {
        return null;
    }
    return <>{children}</>;
};

export const SchemaForm: React.FC<SchemaFormProps> = ({
    formContext,
    schema,
}) => {
    const t = useTranslate();
    const fields = useMemo(() => {
        return [...schema.fields]
            .filter((field) => !isFieldHidden(schema.module, field.name))
            .sort((a, b) => b.priority - a.priority);
    }, [schema]);

    return (
        <Form formContext={formContext}>
            {fields.map((field: UiField) => {
                return (
                    <FieldGate key={field.name} field={field}>
                        <FormItem
                            label={labelOf(field, t)}
                            required={field.required}
                            htmlFor={field.name}
                        >
                            {fieldFactory({
                                field,
                                name: field.name,
                                module: schema.module,
                            })}
                        </FormItem>
                    </FieldGate>
                );
            })}
        </Form>
    );
};
