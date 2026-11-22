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
                templateFailed: "Could not download the template",
                committed: "Import queued",
                chooseFile: "Choose .xlsx / .csv",
                downloadTemplate: "Download template",
                mode: "Mode",
                skipInvalid: "Skip invalid rows",
                allOrNothing: "All or nothing",
                columns: "Columns",
                validRows: "Valid rows",
                commit: "Import valid rows",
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
                templateFailed: "无法下载模板",
                committed: "导入任务已排队",
                chooseFile: "选择 .xlsx / .csv",
                downloadTemplate: "下载模板",
                mode: "导入模式",
                skipInvalid: "跳过无效行",
                allOrNothing: "全部成功或全部回滚",
                columns: "导出列",
                validRows: "有效行数",
                commit: "导入有效行",
            },
        },
    },
};

export default module;
