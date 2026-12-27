import { useMemo, useState } from "react";

import type { ListCtx } from "@/components/extension-points";
import type { UiSchema } from "@/interfaces";
import axiosInstance from "@/libs/axios";
import {
    Button,
    Checkbox,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    FormControl,
    FormControlLabel,
    FormGroup,
    InputLabel,
    MenuItem,
    Select,
    Stack,
    TextField,
    Typography,
} from "@mui/material";
import { useCustom, useNotification, useTranslate } from "@refinedev/core";

export const ExportAction = ({ ctx }: { ctx: ListCtx }) => {
    const t = useTranslate();
    const { open } = useNotification();
    const { result: schemaData } = useCustom<UiSchema>({
        url: `schema/${ctx.module}`,
        method: "get",
    });
    const [openDialog, setOpenDialog] = useState(false);
    const [format, setFormat] = useState<"xlsx" | "csv">("xlsx");
    const [scope, setScope] = useState<"filtered" | "selected">("filtered");
    const [columns, setColumns] = useState<string[] | null>(null);

    const eligible = useMemo(
        () =>
            (schemaData?.data?.fields ?? []).filter(
                (field) =>
                    field.type &&
                    field.exportable !== false &&
                    !field.readOnly
            ),
        [schemaData?.data]
    );
    const selected = columns ?? eligible.map((field) => field.name);

    const toggleColumn = (name: string) => {
        const next = selected.includes(name)
            ? selected.filter((item) => item !== name)
            : [...selected, name];
        setColumns(next.length === eligible.length ? null : next);
    };

    const run = async () => {
        try {
            await axiosInstance.post(`/export/${ctx.module}`, {
                format,
                scope,
                query: { s: ctx.query.s, sort: ctx.query.sort },
                ids: scope === "selected" ? ctx.selectedIds : undefined,
                columns: columns ?? undefined,
            });
            open?.({
                type: "success",
                message: t("importExport.queued", "Export queued"),
            });
            setOpenDialog(false);
            ctx.refresh();
        } catch {
            open?.({
                type: "error",
                message: t("importExport.failed", "Could not start the export"),
            });
        }
    };

    return (
        <>
            <Button onClick={() => setOpenDialog(true)}>
                {t("importExport.export", "Export")}
            </Button>
            <Dialog open={openDialog} onClose={() => setOpenDialog(false)}>
                <DialogTitle>{t("importExport.export", "Export")}</DialogTitle>
                <DialogContent>
                    <Stack spacing={2} sx={{ mt: 1, minWidth: 280 }}>
                        <FormControl fullWidth size="small">
                            <InputLabel>{t("importExport.format", "Format")}</InputLabel>
                            <Select
                                label={t("importExport.format", "Format")}
                                value={format}
                                onChange={(event) =>
                                    setFormat(event.target.value as "xlsx" | "csv")
                                }
                            >
                                <MenuItem value="xlsx">xlsx</MenuItem>
                                <MenuItem value="csv">csv</MenuItem>
                            </Select>
                        </FormControl>
                        <FormControl fullWidth size="small">
                            <InputLabel>{t("importExport.scope", "Rows")}</InputLabel>
                            <Select
                                label={t("importExport.scope", "Rows")}
                                value={scope}
                                onChange={(event) =>
                                    setScope(
                                        event.target.value as "filtered" | "selected"
                                    )
                                }
                            >
                                <MenuItem value="filtered">
                                    {t("importExport.filtered", "Current filter")}
                                </MenuItem>
                                <MenuItem
                                    value="selected"
                                    disabled={ctx.selectedIds.length === 0}
                                >
                                    {t("importExport.selected", "Selected rows")}
                                </MenuItem>
                            </Select>
                        </FormControl>
                        {eligible.length > 0 && (
                            <div>
                                <Typography variant="caption" color="text.secondary">
                                    {t("importExport.columns", "Columns")}
                                </Typography>
                                <FormGroup>
                                    {eligible.map((field) => (
                                        <FormControlLabel
                                            key={field.name}
                                            control={
                                                <Checkbox
                                                    size="small"
                                                    checked={selected.includes(
                                                        field.name
                                                    )}
                                                    onChange={() =>
                                                        toggleColumn(field.name)
                                                    }
                                                />
                                            }
                                            label={field.label}
                                        />
                                    ))}
                                </FormGroup>
                            </div>
                        )}
                    </Stack>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setOpenDialog(false)}>
                        {t("buttons.cancel", "Cancel")}
                    </Button>
                    <Button
                        variant="contained"
                        disabled={selected.length === 0}
                        onClick={() => void run()}
                    >
                        {t("importExport.start", "Start")}
                    </Button>
                </DialogActions>
            </Dialog>
        </>
    );
};

interface PreviewState {
    preview_key: string;
    total: number;
    valid: number;
    errors: { row: number; column: string; message: string }[];
}

export const ImportAction = ({ ctx }: { ctx: ListCtx }) => {
    const t = useTranslate();
    const { open } = useNotification();
    const [dialog, setDialog] = useState(false);
    const [preview, setPreview] = useState<PreviewState | null>(null);
    const [busy, setBusy] = useState(false);
    const [mode, setMode] = useState<"skip_invalid" | "all_or_nothing">(
        "skip_invalid"
    );

    const upload = async (file: File) => {
        setBusy(true);
        try {
            const form = new FormData();
            form.append("file", file);
            const uploaded = await axiosInstance.post(
                "/attachment_file/upload",
                form
            );
            const previewResponse = await axiosInstance.post(
                `/import/${ctx.module}/preview`,
                { attachment_id: uploaded.data.data.id }
            );
            setPreview(previewResponse.data.data);
        } catch {
            open?.({
                type: "error",
                message: t("importExport.previewFailed", "Could not read the file"),
            });
        } finally {
            setBusy(false);
        }
    };

    const downloadTemplate = async () => {
        try {
            const response = await axiosInstance.get(
                `/import/${ctx.module}/template?format=xlsx`,
                { responseType: "blob" }
            );
            const url = URL.createObjectURL(response.data);
            const link = document.createElement("a");
            link.href = url;
            link.download = `${ctx.module}-template.xlsx`;
            link.click();
            URL.revokeObjectURL(url);
        } catch {
            open?.({
                type: "error",
                message: t("importExport.templateFailed", "Could not download the template"),
            });
        }
    };

    const commit = async () => {
        if (!preview) return;
        await axiosInstance.post(`/import/${ctx.module}/commit`, {
            preview_id: preview.preview_key,
            mode,
        });
        open?.({
            type: "success",
            message: t("importExport.committed", "Import queued"),
        });
        setDialog(false);
        setPreview(null);
        ctx.refresh();
    };

    return (
        <>
            <Button onClick={() => setDialog(true)}>
                {t("importExport.import", "Import")}
            </Button>
            <Dialog open={dialog} onClose={() => setDialog(false)} fullWidth>
                <DialogTitle>{t("importExport.import", "Import")}</DialogTitle>
                <DialogContent>
                    <Stack spacing={2} sx={{ mt: 1 }}>
                        <Stack direction="row" spacing={1}>
                            <Button
                                component="label"
                                variant="outlined"
                                disabled={busy}
                            >
                                {t("importExport.chooseFile", "Choose .xlsx / .csv")}
                                <input
                                    hidden
                                    type="file"
                                    accept=".xlsx,.csv"
                                    onChange={(event) => {
                                        const file = event.target.files?.[0];
                                        if (file) void upload(file);
                                    }}
                                />
                            </Button>
                            <Button onClick={() => void downloadTemplate()}>
                                {t(
                                    "importExport.downloadTemplate",
                                    "Download template"
                                )}
                            </Button>
                        </Stack>
                        {preview && (
                            <>
                                <Typography variant="body2">
                                    {t("importExport.validRows", "Valid rows")}:{" "}
                                    {preview.valid} / {preview.total}
                                </Typography>
                                {preview.errors.slice(0, 5).map((error) => (
                                    <Typography
                                        key={`${error.row}-${error.column}`}
                                        variant="caption"
                                        color="error"
                                    >
                                        {error.row} · {error.column}: {error.message}
                                    </Typography>
                                ))}
                                <FormControl fullWidth size="small">
                                    <InputLabel>
                                        {t("importExport.mode", "Mode")}
                                    </InputLabel>
                                    <Select
                                        label={t("importExport.mode", "Mode")}
                                        value={mode}
                                        onChange={(event) =>
                                            setMode(
                                                event.target.value as
                                                    | "skip_invalid"
                                                    | "all_or_nothing"
                                            )
                                        }
                                    >
                                        <MenuItem value="skip_invalid">
                                            {t(
                                                "importExport.skipInvalid",
                                                "Skip invalid rows"
                                            )}
                                        </MenuItem>
                                        <MenuItem value="all_or_nothing">
                                            {t(
                                                "importExport.allOrNothing",
                                                "All or nothing"
                                            )}
                                        </MenuItem>
                                    </Select>
                                </FormControl>
                            </>
                        )}
                    </Stack>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setDialog(false)}>
                        {t("buttons.cancel", "Cancel")}
                    </Button>
                    <Button
                        variant="contained"
                        disabled={!preview || preview.valid === 0}
                        onClick={() => void commit()}
                    >
                        {t("importExport.commit", "Import valid rows")}
                    </Button>
                </DialogActions>
            </Dialog>
        </>
    );
};
