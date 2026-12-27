import { useMemo } from "react";
import { UseFormReturn } from "react-hook-form";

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
                    <FormItem
                        key={field.name}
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
                );
            })}
        </Form>
    );
};
