import { UiField, UiSchema } from "@/interfaces";
import { useMemo } from "react";
import { UseFormReturn } from "react-hook-form";
import { Form, FormItem } from "../form";
import { fieldFactory } from "./field-factory";

interface SchemaFormProps {
    formContext?: UseFormReturn;
    schema: UiSchema;
}

export const SchemaForm: React.FC<SchemaFormProps> = ({
    formContext,
    schema,
}) => {
    const fields = useMemo(() => {
        return [...schema.fields].sort((a, b) => b.priority - a.priority);
    }, [schema]);

    return (
        <Form formContext={formContext}>
            {fields.map((field: UiField) => {
                return (
                    <FormItem
                        key={field.name}
                        label={field.label}
                        required={field.required}
                        htmlFor={field.name}
                    >
                        {fieldFactory({ field, name: field.name })}
                    </FormItem>
                );
            })}
        </Form>
    );
};
