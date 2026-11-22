import type { AppModule } from "../registry";

import { ExportAction, ImportAction } from "./actions";

const module: AppModule = {
    extensions: {
        toolbar: [
            {
                id: "import_export.export",
                order: 200,
                visible: (ctx) => ctx.can("export"),
                Component: ExportAction,
            },
            {
                id: "import_export.import",
                order: 210,
                visible: (ctx) => ctx.can("import"),
                Component: ImportAction,
            },
        ],
    },
    locales: {
        en: {
            importExport: {
                export: "Export",
                import: "Import",
                format: "Format",
                scope: "Rows",
                filtered: "Current filter",
                selected: "Selected rows",
                start: "Start",
                queued: "Export queued",
                failed: "Could not start the export",
                previewFailed: "Could not read the file",
                committed: "Import queued",
                chooseFile: "Choose .xlsx / .csv",
                validRows: "Valid rows",
                commit: "Import valid rows",
                templateHint:
                    "Download the template from the API first; labels are used as headers.",
            },
        },
        zh: {
            importExport: {
                export: "导出",
                import: "导入",
                format: "格式",
                scope: "数据范围",
                filtered: "当前筛选",
                selected: "已选行",
                start: "开始",
                queued: "导出任务已排队",
                failed: "无法开始导出",
                previewFailed: "无法读取文件",
                committed: "导入任务已排队",
                chooseFile: "选择 .xlsx / .csv",
                validRows: "有效行数",
                commit: "导入有效行",
                templateHint:
                    "请先从接口下载模板；表头使用字段标签。",
            },
        },
    },
};

export default module;
