import { useEffect, useRef, useState } from "react";
import { useController, useFormContext } from "react-hook-form";

import axiosInstance from "@/libs/axios";
import { Button, Chip, FormHelperText, Stack } from "@mui/material";
import { useTranslate } from "@refinedev/core";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

/** Single attachment upload; the form value is the attachment id. */
const UploadForm = ({ field, name, required, renderHelp }: FormFieldProps) => {
    const t = useTranslate();
    const { control } = useFormContext();
    const { field: controllerField } = useController({ name, control });
    const inputRef = useRef<HTMLInputElement>(null);
    const [busy, setBusy] = useState(false);
    const [failed, setFailed] = useState(false);
    const [fileName, setFileName] = useState<string | null>(null);
    const value = controllerField.value as number | null | undefined;

    useEffect(() => {
        if (typeof value !== "number") {
            setFileName(null);
            return;
        }
        let cancelled = false;
        axiosInstance
            .get(`/attachment_file/${value}`)
            .then(({ data }) => {
                if (!cancelled && data?.name) {
                    setFileName(data.name);
                }
            })
            .catch(() => undefined);
        return () => {
            cancelled = true;
        };
    }, [value]);

    const onFile = async (file: File | undefined) => {
        if (!file) {
            return;
        }
        setBusy(true);
        setFailed(false);
        try {
            const form = new FormData();
            form.append("file", file);
            const { data } = await axiosInstance.post(
                "/attachment_file/upload",
                form
            );
            controllerField.onChange(data.id);
            setFileName(data.name ?? file.name);
        } catch {
            setFailed(true);
        } finally {
            setBusy(false);
        }
    };

    return (
        <Stack spacing={0.5}>
            <Stack direction="row" spacing={1} alignItems="center">
                <Button
                    variant="outlined"
                    size="small"
                    disabled={busy}
                    onClick={() => inputRef.current?.click()}
                >
                    {t("buttons.upload", { defaultValue: "Upload" })}
                </Button>
                {typeof value === "number" && (
                    <Chip
                        size="small"
                        label={fileName ?? `#${value}`}
                        onDelete={() => {
                            controllerField.onChange(null);
                            setFileName(null);
                        }}
                    />
                )}
                <input
                    ref={inputRef}
                    type="file"
                    hidden
                    required={required}
                    onChange={(event) => {
                        void onFile(event.target.files?.[0]);
                        event.target.value = "";
                    }}
                />
            </Stack>
            <FormHelperText error={failed}>
                {failed
                    ? t("messages.uploadFailed", {
                          defaultValue: "Upload failed",
                      })
                    : helperTextOf(field, renderHelp)}
            </FormHelperText>
        </Stack>
    );
};

const upload: FieldTypeDef = {
    Form: UploadForm,
    defaultValue: () => null,
    Column: (_field, { base }) => ({
        ...base,
        enableSorting: false,
        enableColumnFilter: false,
        Cell: ({ cell }) => {
            const value = cell.getValue();
            return value === null || value === undefined ? "-" : `#${value}`;
        },
    }),
};

export const uploadFieldTypes: Record<string, FieldTypeDef> = {
    upload,
};
