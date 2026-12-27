import { lazy, Suspense, useEffect, useState } from "react";
import isEqual from "lodash/isEqual";
import { useController, useFormContext } from "react-hook-form";

import Delete from "@mui/icons-material/Delete";
import {
    Button,
    FormHelperText,
    IconButton,
    Stack,
    Switch,
    TextField,
} from "@mui/material";
import { useTranslate } from "@refinedev/core";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

// Loaded only when a nested JSON value actually needs the code editor, so
// the blend of CodeMirror stays out of the initial bundle.
const JsonCodeEditor = lazy(() => import("./json-code-editor"));

const stringify = (value: unknown): string => {
    if (value === null || value === undefined) {
        return "";
    }
    return typeof value === "string" ? value : JSON.stringify(value, null, 2);
};

const isPlainScalar = (value: unknown): boolean =>
    value === null ||
    typeof value === "string" ||
    typeof value === "number" ||
    typeof value === "boolean";

const isScalarRecord = (value: unknown): value is Record<string, unknown> =>
    typeof value === "object" &&
    value !== null &&
    !Array.isArray(value) &&
    Object.values(value).every(isPlainScalar);

const isScalarArray = (value: unknown): value is unknown[] =>
    Array.isArray(value) && value.every(isPlainScalar);

type EditorProps = {
    value: unknown;
    onChange: (value: unknown) => void;
};

/** Flat dictionaries (locale labels, small configs) as key/value rows. */
const RecordEditor = ({ value, onChange }: EditorProps) => {
    const t = useTranslate();
    const entries = Object.entries(value as Record<string, unknown>);

    const rebuild = (next: [string, unknown][]) =>
        onChange(Object.fromEntries(next));

    const coerce = (previous: unknown, text: string): unknown => {
        if (typeof previous === "number") {
            const num = Number(text);
            return text.trim() === "" || Number.isNaN(num) ? text : num;
        }
        if (typeof previous === "boolean") {
            return text === "true";
        }
        return text;
    };

    return (
        <Stack spacing={1}>
            {entries.map(([key, entryValue], index) => (
                <Stack key={index} direction="row" spacing={1}>
                    <TextField
                        size="small"
                        fullWidth
                        placeholder="key"
                        value={key}
                        onChange={(event) => {
                            const next = entries.map(([k, v], i) =>
                                i === index ? [event.target.value, v] : [k, v]
                            );
                            rebuild(next as [string, unknown][]);
                        }}
                    />
                    <TextField
                        size="small"
                        fullWidth
                        placeholder="value"
                        value={String(entryValue ?? "")}
                        onChange={(event) => {
                            const next = entries.map(([k, v], i) =>
                                i === index
                                    ? [k, coerce(v, event.target.value)]
                                    : [k, v]
                            );
                            rebuild(next as [string, unknown][]);
                        }}
                    />
                    <IconButton
                        aria-label="delete"
                        onClick={() =>
                            rebuild(
                                entries.filter((_, i) => i !== index) as [
                                    string,
                                    unknown,
                                ][]
                            )
                        }
                    >
                        <Delete fontSize="small" />
                    </IconButton>
                </Stack>
            ))}
            <Button
                size="small"
                onClick={() => rebuild([...entries, ["", ""]])}
            >
                {t("buttons.create", { defaultValue: "Add" })}
            </Button>
        </Stack>
    );
};

const parseList = (text: string): unknown[] => {
    const tokens = text
        .split(",")
        .map((token) => token.trim())
        .filter((token) => token !== "");
    const numeric = tokens.every((token) => /^-?\d+(\.\d+)?$/.test(token));
    return numeric ? tokens.map(Number) : tokens;
};

/** Scalar lists (role ids, tags) as one comma-separated input. */
const ScalarArrayEditor = ({ value, onChange }: EditorProps) => {
    const list = value as unknown[];
    const [text, setText] = useState(() => list.join(", "));

    useEffect(() => {
        setText((previous) =>
            isEqual(parseList(previous), value) ? previous : list.join(", ")
        );
    }, [value]);

    return (
        <TextField
            fullWidth
            size="small"
            value={text}
            onChange={(event) => {
                setText(event.target.value);
                onChange(parseList(event.target.value));
            }}
        />
    );
};

/** Arbitrary JSON in a lazy-loaded code editor; invalid JSON blocks submit. */
const TextEditor = ({
    field,
    name,
    required,
    renderHelp,
    value,
    onChange,
    onBlur,
}: FormFieldProps & EditorProps & { onBlur: () => void }) => {
    const { setError, clearErrors } = useFormContext();
    const [text, setText] = useState(() => stringify(value));
    const [invalid, setInvalid] = useState(false);

    // The form mounts before the record arrives; follow later external
    // values (edit loads, reset) without clobbering in-progress typing.
    useEffect(() => {
        setText((previous) => {
            if (!previous.trim()) {
                return stringify(value);
            }
            try {
                return isEqual(JSON.parse(previous), value)
                    ? previous
                    : stringify(value);
            } catch {
                return previous;
            }
        });
    }, [value]);

    const handleTextChange = (next: string) => {
        setText(next);
        if (!next.trim()) {
            onChange(null);
            setInvalid(false);
            clearErrors(name);
            return;
        }
        try {
            onChange(JSON.parse(next));
            setInvalid(false);
            clearErrors(name);
        } catch {
            setInvalid(true);
            setError(name, { type: "validate", message: "Invalid JSON" });
        }
    };

    const helper = invalid
        ? "Invalid JSON"
        : helperTextOf(field, renderHelp);

    return (
        <>
            <Suspense
                fallback={
                    <TextField
                        id={name}
                        name={name}
                        fullWidth
                        multiline
                        required={required}
                        value={text}
                        onChange={(event) =>
                            handleTextChange(event.target.value)
                        }
                        onBlur={onBlur}
                        error={invalid}
                        helperText={helper}
                    />
                }
            >
                <JsonCodeEditor
                    value={text}
                    onChange={handleTextChange}
                    onBlur={onBlur}
                />
            </Suspense>
            <FormHelperText error={invalid}>{helper}</FormHelperText>
        </>
    );
};

/** Pick the friendliest editor for the value's current shape. */
const JsonForm = (props: FormFieldProps) => {
    const { name, required } = props;
    const { control } = useFormContext();
    const { field: controllerField } = useController({ name, control });
    const value = controllerField.value as unknown;
    const common = {
        value,
        onChange: controllerField.onChange,
    };

    if (typeof value === "string") {
        return (
            <TextField
                id={name}
                name={name}
                fullWidth
                size="small"
                required={required}
                value={value}
                onChange={(event) =>
                    controllerField.onChange(event.target.value || null)
                }
                onBlur={controllerField.onBlur}
            />
        );
    }
    if (typeof value === "number") {
        return (
            <TextField
                id={name}
                name={name}
                fullWidth
                size="small"
                type="number"
                required={required}
                value={value}
                onChange={(event) => {
                    const next = event.target.value;
                    controllerField.onChange(
                        next === "" ? null : Number(next)
                    );
                }}
                onBlur={controllerField.onBlur}
            />
        );
    }
    if (typeof value === "boolean") {
        return (
            <Switch
                id={name}
                checked={value}
                onChange={(event) =>
                    controllerField.onChange(event.target.checked)
                }
                onBlur={controllerField.onBlur}
            />
        );
    }
    if (isScalarRecord(value)) {
        return <RecordEditor {...common} />;
    }
    if (isScalarArray(value)) {
        return <ScalarArrayEditor {...common} />;
    }
    return <TextEditor {...props} {...common} onBlur={controllerField.onBlur} />;
};

const json: FieldTypeDef = {
    Form: JsonForm,
    defaultValue: () => null,
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => {
            const value = cell.getValue();
            if (value === null || value === undefined) {
                return "-";
            }
            const text = JSON.stringify(value);
            return text.length > 80 ? `${text.slice(0, 80)}…` : text;
        },
    }),
};

export const jsonFieldTypes: Record<string, FieldTypeDef> = {
    json,
};
