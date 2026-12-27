import dayjs, { Dayjs } from "dayjs";
import {
    FieldPath,
    FieldValues,
    useController,
    UseControllerProps,
} from "react-hook-form";

import {
    DatePicker,
    DatePickerProps,
    DateTimePicker,
    DateTimePickerProps,
} from "@mui/x-date-pickers";

export type DatePickerFieldProps<
    TFieldValues extends FieldValues = FieldValues,
    TName extends FieldPath<TFieldValues> = FieldPath<TFieldValues>
> = {
    name: TName;
    required?: boolean;
    helperText?: React.ReactNode;
    /** Show a time picker too; the value is still serialized with `format`. */
    withTime?: boolean;
    format?: string;
    rules?: UseControllerProps<TFieldValues, TName>["rules"];
} & Omit<DatePickerProps<Dayjs>, "value" | "onChange"> &
    Omit<DateTimePickerProps<Dayjs>, "value" | "onChange">;

/**
 * Date / datetime input bound to react-hook-form.
 *
 * The form value stays a string in `format`, which is what the backend stores;
 * dayjs only exists for display. An empty picker clears the field to `null`.
 */
export const DatePickerField = <
    TFieldValues extends FieldValues = FieldValues,
    TName extends FieldPath<TFieldValues> = FieldPath<TFieldValues>
>({
    name,
    required,
    helperText,
    withTime = false,
    format = "YYYY-MM-DD",
    rules,
    ...rest
}: DatePickerFieldProps<TFieldValues, TName>) => {
    const { field, fieldState } = useController({ name, rules });
    const common = {
        ...rest,
        value: field.value ? dayjs(field.value as string) : null,
        format,
        onChange: (next: Dayjs | null) =>
            field.onChange(next ? next.format(format) : null),
        onClose: () => field.onBlur(),
        slotProps: {
            textField: {
                required,
                error: !!fieldState.error,
                helperText: fieldState.error?.message ?? helperText,
                onBlur: () => field.onBlur(),
            },
        },
    };
    return withTime ? (
        <DateTimePicker {...(common as DateTimePickerProps<Dayjs>)} />
    ) : (
        <DatePicker {...(common as DatePickerProps<Dayjs>)} />
    );
};

export default DatePickerField;
