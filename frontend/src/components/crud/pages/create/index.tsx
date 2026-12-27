import { FORM_LAYOUT } from "@/constants";

import { CrudDialogForm, CrudDrawerForm } from "../../components";

export const Create = () => {
    return FORM_LAYOUT === "drawer" ? (
        <CrudDrawerForm action="create" />
    ) : (
        <CrudDialogForm action="create" />
    );
};
