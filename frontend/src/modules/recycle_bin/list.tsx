import { useCallback, useEffect, useMemo, useState } from "react";
import {
    MaterialReactTable,
    useMaterialReactTable,
} from "material-react-table";
import { useParams } from "react-router";

import { Paper } from "@/components";
import { columnDefFactory } from "@/components/crud/pages/list/column-factory";
import { RefineListView } from "@/components/refine-list-view";
import { UiField, UiSchema } from "@/interfaces";
import axiosInstance from "@/libs/axios";
import {
    Button,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    Stack,
    TextField,
    Typography,
} from "@mui/material";
import { useCustom, useTranslate } from "@refinedev/core";

interface RecycledRow {
    id: number | string;
    deleted_at?: string | null;
    deleted_by?: string | null;
    [key: string]: unknown;
}

interface Failure {
    id: number | string;
    code: string;
    message: string;
}

const PAGE_SIZE = 10;

/** Recycle bin of one module: restore or purge soft-deleted rows. */
export const RecycleBinList = () => {
    const { resource = "" } = useParams();
    const t = useTranslate();
    const [rows, setRows] = useState<RecycledRow[]>([]);
    const [total, setTotal] = useState(0);
    const [page, setPage] = useState(0);
    const [selection, setSelection] = useState<Record<string, boolean>>({});
    const [failures, setFailures] = useState<Failure[] | null>(null);
    const [purgeOpen, setPurgeOpen] = useState(false);
    const [confirmCount, setConfirmCount] = useState("");

    const { result: schemaData } = useCustom<UiSchema>({
        url: `schema/${resource}`,
        method: "get",
        config: { query: { type: "list" } },
    });

    const load = useCallback(async () => {
        const { data } = await axiosInstance.get(`/recycle_bin/${resource}`, {
            params: { page: page + 1, size: PAGE_SIZE },
        });
        setRows(data.items ?? []);
        setTotal(data.total ?? 0);
        setSelection({});
    }, [resource, page]);

    useEffect(() => {
        void load();
    }, [load]);

    const columns = useMemo(() => {
        const fields = (schemaData?.data?.fields ?? [])
            .filter((field: UiField) => !!field.type && !field.hideInList)
            .sort(
                (left: UiField, right: UiField) =>
                    right.priority - left.priority
            )
            .map((field: UiField) => columnDefFactory(field, t));
        return [
            ...fields,
            {
                accessorKey: "deleted_at",
                header: t("recycleBin.deletedAt", "Deleted at"),
                enableColumnFilter: false,
            },
            {
                accessorKey: "deleted_by",
                header: t("recycleBin.deletedBy", "Deleted by"),
                enableColumnFilter: false,
            },
        ];
    }, [schemaData?.data, t]);

    const table = useMaterialReactTable({
        columns,
        data: rows,
        getRowId: (row) => String(row.id),
        enableColumnFilters: false,
        enableGlobalFilter: false,
        manualPagination: true,
        rowCount: total,
        pageCount: Math.max(1, Math.ceil(total / PAGE_SIZE)),
        state: {
            rowSelection: selection,
            pagination: { pageIndex: page, pageSize: PAGE_SIZE },
        },
        onRowSelectionChange: setSelection,
        onPaginationChange: (updater) => {
            const next =
                typeof updater === "function"
                    ? updater({ pageIndex: page, pageSize: PAGE_SIZE })
                    : updater;
            setPage(next.pageIndex);
        },
        renderTopToolbarCustomActions: () => {
            const ids = Object.keys(selection);
            return (
                <Stack direction="row" spacing={1}>
                    <Button
                        variant="contained"
                        disabled={ids.length === 0}
                        onClick={() => void restore(selectedIds())}
                    >
                        {t("recycleBin.restore", "Restore")}
                    </Button>
                    <Button
                        color="error"
                        variant="outlined"
                        disabled={ids.length === 0}
                        onClick={() => {
                            setConfirmCount("");
                            setPurgeOpen(true);
                        }}
                    >
                        {t("recycleBin.purge", "Delete permanently")}
                    </Button>
                </Stack>
            );
        },
    });

    function selectedIds(): (string | number)[] {
        return Object.keys(selection).map((key) =>
            Number.isNaN(Number(key)) ? key : Number(key)
        );
    }

    async function restore(selected: (string | number)[]) {
        const { data } = await axiosInstance.post(
            `/recycle_bin/${resource}/restore`,
            { ids: selected }
        );
        if (data.failed?.length) {
            setFailures(data.failed);
        }
        await load();
    }

    async function purge() {
        const ids = selectedIds();
        const { data } = await axiosInstance.post(
            `/recycle_bin/${resource}/purge`,
            { ids, confirm_count: Number(confirmCount) }
        );
        setPurgeOpen(false);
        if (data.failed?.length) {
            setFailures(data.failed);
        }
        await load();
    }

    return (
        <>
            <RefineListView>
                <Paper>
                    <MaterialReactTable table={table} />
                </Paper>
            </RefineListView>

            <Dialog open={purgeOpen} onClose={() => setPurgeOpen(false)}>
                <DialogTitle>
                    {t("recycleBin.purgeTitle", "Delete permanently")}
                </DialogTitle>
                <DialogContent>
                    <Typography variant="body2" gutterBottom>
                        {t(
                            "recycleBin.purgeHint",
                            "This cannot be undone. Type the number of selected rows to confirm."
                        )}
                    </Typography>
                    <TextField
                        autoFocus
                        fullWidth
                        margin="dense"
                        value={confirmCount}
                        onChange={(event) =>
                            setConfirmCount(event.target.value)
                        }
                        label={`${t(
                            "recycleBin.confirmCount",
                            "Selected rows"
                        )}: ${selectedIds().length}`}
                    />
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setPurgeOpen(false)}>
                        {t("buttons.cancel", "Cancel")}
                    </Button>
                    <Button
                        color="error"
                        variant="contained"
                        disabled={Number(confirmCount) !== selectedIds().length}
                        onClick={() => void purge()}
                    >
                        {t("recycleBin.purge", "Delete permanently")}
                    </Button>
                </DialogActions>
            </Dialog>

            <Dialog open={!!failures} onClose={() => setFailures(null)}>
                <DialogTitle>
                    {t(
                        "recycleBin.failedTitle",
                        "Some rows could not be processed"
                    )}
                </DialogTitle>
                <DialogContent dividers>
                    <Stack spacing={1}>
                        {(failures ?? []).map((failure) => (
                            <Typography
                                key={String(failure.id)}
                                variant="body2"
                            >
                                {failure.id} —{" "}
                                {t(
                                    `recycleBin.codes.${failure.code}`,
                                    failure.code
                                )}
                                : {failure.message}
                            </Typography>
                        ))}
                    </Stack>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setFailures(null)}>
                        {t("buttons.close", "Close")}
                    </Button>
                </DialogActions>
            </Dialog>
        </>
    );
};
