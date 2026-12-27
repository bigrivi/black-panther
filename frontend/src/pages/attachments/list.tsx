import { useCallback, useMemo, useState } from "react";
import { MaterialReactTable, MRT_ColumnDef } from "material-react-table";

import { DeleteButton, Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { defaultDataTimeFormat } from "@/constants";
import { downloadAttachment, useAttachmentUrl, useTable } from "@/hooks";
import { IAttachmentFile } from "@/interfaces";
import { formatFileSize } from "@/utils/common";
import { DownloadOutlined, VisibilityOutlined } from "@mui/icons-material";
import {
    Box,
    Chip,
    Dialog,
    DialogContent,
    DialogTitle,
    IconButton,
    Stack,
} from "@mui/material";
import { useCan, useHandleNotification, useTranslate } from "@refinedev/core";
import { DateField, RefreshButton } from "@refinedev/mui";

const isImage = (file: IAttachmentFile) =>
    file.mime_type?.startsWith("image/") ?? false;

/** Image preview fetched with the bearer token, one request per open. */
const AttachmentPreview = ({
    file,
    onClose,
}: {
    file?: IAttachmentFile;
    onClose: () => void;
}) => {
    const url = useAttachmentUrl(file?.id);

    return (
        <Dialog open={!!file} onClose={onClose} maxWidth="md" fullWidth>
            <DialogTitle>{file?.name}</DialogTitle>
            <DialogContent>
                {url && (
                    <Box
                        component="img"
                        src={url}
                        alt={file?.name}
                        sx={{ maxWidth: "100%", display: "block", mx: "auto" }}
                    />
                )}
            </DialogContent>
        </Dialog>
    );
};

export const AttachmentFileList = () => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const [preview, setPreview] = useState<IAttachmentFile>();
    const { data: canDownload } = useCan({
        resource: "attachment_file",
        action: "download",
    });

    const onDownload = useCallback(
        async (file: IAttachmentFile) => {
            try {
                await downloadAttachment(file.id, file.name);
            } catch {
                handleNotification?.({
                    type: "error",
                    message: t("attachments.downloadFailed"),
                    key: "attachment-download",
                });
            }
        },
        [handleNotification, t]
    );

    const columns = useMemo<MRT_ColumnDef<IAttachmentFile>[]>(
        () => [
            {
                accessorKey: "name",
                header: t("attachments.fields.name"),
                grow: true,
            },
            {
                accessorKey: "size",
                header: t("attachments.fields.size"),
                size: 110,
                enableColumnFilter: false,
                Cell: ({ row }) => formatFileSize(row.original.size),
            },
            {
                accessorKey: "extension",
                header: t("attachments.fields.type"),
                size: 140,
                Cell: ({ row }) => (
                    <Stack direction="row" spacing={1} alignItems="center">
                        <Chip
                            size="small"
                            label={(
                                row.original.extension ?? "-"
                            ).toUpperCase()}
                        />
                        <Box
                            component="span"
                            sx={{
                                color: "text.secondary",
                                fontSize: 12,
                            }}
                        >
                            {row.original.mime_type}
                        </Box>
                    </Stack>
                ),
            },
            {
                id: "author.login_name",
                accessorFn: (row) =>
                    row.author?.user_name ?? row.author?.login_name,
                header: t("attachments.fields.author"),
                size: 140,
                Cell: ({ cell }) => cell.getValue<string>() ?? "-",
            },
            {
                accessorKey: "is_used",
                header: t("attachments.fields.status"),
                size: 120,
                filterVariant: "select",
                filterSelectOptions: [
                    {
                        label: t("attachments.used"),
                        value: "true",
                    },
                    {
                        label: t("attachments.unused"),
                        value: "false",
                    },
                ],
                Cell: ({ row }) => (
                    <Chip
                        size="small"
                        variant="outlined"
                        color={row.original.is_used ? "success" : "default"}
                        label={t(
                            row.original.is_used
                                ? "attachments.used"
                                : "attachments.unused"
                        )}
                    />
                ),
            },
            {
                accessorKey: "created_at",
                accessorFn: (row) => row.created_at && new Date(row.created_at),
                header: t("attachments.fields.createdAt"),
                size: 200,
                filterFn: "between",
                filterVariant: "datetime-range",
                Cell: ({ row }) => (
                    <DateField
                        value={row.original.created_at}
                        format={defaultDataTimeFormat}
                    />
                ),
            },
            {
                accessorKey: "actions",
                header: t("table.actions"),
                enableColumnFilter: false,
                enableSorting: false,
                size: 150,
                Cell: ({ row }) => (
                    <Stack direction="row" alignItems="center">
                        {canDownload?.can && isImage(row.original) && (
                            <IconButton
                                title={t("attachments.preview")}
                                onClick={() => setPreview(row.original)}
                            >
                                <VisibilityOutlined fontSize="small" />
                            </IconButton>
                        )}
                        {canDownload?.can && (
                            <IconButton
                                title={t("attachments.download")}
                                onClick={() => onDownload(row.original)}
                            >
                                <DownloadOutlined fontSize="small" />
                            </IconButton>
                        )}
                        <DeleteButton
                            hideText
                            resource="attachment_file"
                            recordItemId={row.original.id}
                        />
                    </Stack>
                ),
            },
        ],
        [canDownload?.can, onDownload, t]
    );

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable<IAttachmentFile>({
        refineCoreProps: { resource: "attachment_file" },
        columns,
        enableColumnPinning: true,
        initialState: { columnPinning: { right: ["actions"] } },
    });

    return (
        <>
            <RefineListView
                headerButtons={() => [
                    <RefreshButton
                        key="refresh"
                        onClick={() => tableQuery.refetch()}
                    />,
                ]}
            >
                <Paper>
                    <MaterialReactTable table={table} />
                </Paper>
            </RefineListView>
            <AttachmentPreview
                file={preview}
                onClose={() => setPreview(undefined)}
            />
        </>
    );
};
