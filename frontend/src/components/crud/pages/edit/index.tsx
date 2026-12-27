import { FORM_LAYOUT } from "@/constants";

import { CrudDialogForm, CrudDrawerForm } from "../../components";

export const Edit = () => {
    return FORM_LAYOUT === "drawer" ? (
        <CrudDrawerForm action="edit" />
    ) : (
        <CrudDialogForm action="edit" />
    );
};
