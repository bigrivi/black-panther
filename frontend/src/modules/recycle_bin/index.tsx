import type { ListCtx } from "@/components/extension-points";
import RestoreFromTrashIcon from "@mui/icons-material/RestoreFromTrash";
import { Button } from "@mui/material";
import { useGo, useTranslate } from "@refinedev/core";

import type { AppModule } from "../registry";

import { RecycleBinList } from "./list";

const OpenRecycleBin = ({ ctx }: { ctx: ListCtx }) => {
    const t = useTranslate();
    const go = useGo();
    return (
        <Button
            startIcon={<RestoreFromTrashIcon />}
            onClick={() =>
                go({ to: `/${ctx.module}/recycle`, type: "push" })
            }
        >
            {t("recycleBin.open", "Recycle bin")}
        </Button>
    );
};

const module: AppModule = {
    routes: [
        {
            path: "/:resource/recycle",
            element: <RecycleBinList />,
        },
    ],
    extensions: {
        toolbar: [
            {
                id: "recycle_bin.open",
                order: 100,
                visible: (ctx) => ctx.can("recycle"),
                Component: OpenRecycleBin,
            },
        ],
    },
    locales: {
        en: {
            recycleBin: {
                open: "Recycle bin",
                title: "Recycle bin",
                restore: "Restore",
                purge: "Delete permanently",
                purgeTitle: "Delete permanently",
                purgeHint:
                    "This cannot be undone. Type the number of selected rows to confirm.",
                confirmCount: "Selected rows",
                deletedAt: "Deleted at",
                deletedBy: "Deleted by",
                failedTitle: "Some rows could not be processed",
                codes: {
                    not_found: "Not found",
                    unique_conflict: "Unique value conflict",
                    parent_deleted: "Parent is still deleted",
                    in_use: "Still referenced",
                },
            },
        },
        zh: {
            recycleBin: {
                open: "回收站",
                title: "回收站",
                restore: "恢复",
                purge: "彻底删除",
                purgeTitle: "彻底删除",
                purgeHint: "此操作不可撤销。请输入选中的行数确认。",
                confirmCount: "已选行数",
                deletedAt: "删除时间",
                deletedBy: "删除人",
                failedTitle: "部分记录处理失败",
                codes: {
                    not_found: "记录不存在",
                    unique_conflict: "唯一值冲突",
                    parent_deleted: "父记录仍在回收站",
                    in_use: "仍被引用",
                },
            },
        },
    },
};

export default module;
