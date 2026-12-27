import { PropsWithChildren } from "react";

import { useResourceParams } from "@refinedev/core";

import { Create as GeneratedCreate } from "./pages/create";
import { Edit as GeneratedEdit } from "./pages/edit";
import { List as GeneratedList } from "./pages/list";
import { getModuleOverride } from "./overrides";

/** The generated list page, unless the module replaces the whole page. */
export const List = ({ children }: PropsWithChildren) => {
    const { resource } = useResourceParams();
    const Override = getModuleOverride(resource?.name)?.List;
    if (Override) {
        // `children` is the nested create/edit outlet, so it stays mounted.
        return (
            <>
                <Override />
                {children}
            </>
        );
    }
    return <GeneratedList>{children}</GeneratedList>;
};

export const Create = () => {
    const { resource } = useResourceParams();
    const Override = getModuleOverride(resource?.name)?.Create;
    return Override ? <Override /> : <GeneratedCreate />;
};

export const Edit = () => {
    const { resource } = useResourceParams();
    const Override = getModuleOverride(resource?.name)?.Edit;
    return Override ? <Override /> : <GeneratedEdit />;
};
