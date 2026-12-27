import { TextFieldElement } from "react-hook-form-mui";

import type { AppModule } from "@/modules/registry";
import { Toys } from "@mui/icons-material";

/**
 * Reference frontend half of the `toy` demo module (P4-10).
 *
 * Drop this directory's `index.ts` in and the module appears: its menu entry,
 * own translations and field/column overrides are picked up by
 * `src/modules/registry.ts`. The backend half is `backend/app/modules/toy/`.
 */
const module: AppModule = {
    resources: (t) => [
        {
            name: "toy",
            list: "/toy",
            create: "/toy/create",
            edit: "/toy/edit/:id",
            meta: {
                canDelete: true,
                label: t("toy.title"),
                icon: <Toys />,
                parent: "business_modules",
            },
        },
    ],
    locales: {
        en: {
            toy: {
                title: "Toy",
                actions: { add: "Create Toy", edit: "Edit Toy" },
                fields: {
                    text1: "Text 1",
                    text2: "Text 2",
                    textarea1: "Textarea",
                    switch1: "Switch",
                    checkbox1: "Checkbox",
                    select1: "Select",
                    position: "Position",
                    department: "Department",
                    details: "Details",
                    created_at: "Created At",
                },
            },
        },
        zh: {
            toy: {
                title: "玩具",
                actions: { add: "创建玩具", edit: "编辑玩具" },
                fields: {
                    text1: "文本 1",
                    text2: "文本 2",
                    textarea1: "多行文本",
                    switch1: "开关",
                    checkbox1: "勾选框",
                    select1: "下拉选择",
                    position: "职位",
                    department: "部门",
                    details: "明细",
                    created_at: "创建时间",
                },
            },
        },
    },
    overrides: {
        fields: {
            // Values are rendered per custom field definition (CF-7); the raw
            // JSON blob must not appear in the generated form.
            custom_data: { hidden: true },
            text1: {
                Form: ({ name, required }) => (
                    <TextFieldElement
                        name={name}
                        required={required}
                        fullWidth
                        InputProps={{ sx: { fontFamily: "monospace" } }}
                    />
                ),
            },
        },
        columns: {
            text2: (base) => ({
                ...base,
                Cell: ({ cell }) => (
                    <strong>{String(cell.getValue() ?? "")}</strong>
                ),
            }),
        },
    },
};

export default module;
