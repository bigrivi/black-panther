import { useResource } from "@refinedev/core";
import { PropsWithChildren } from "react";
import { getModuleOverride } from "./overrides";
import { Create as GeneratedCreate } from "./pages/create";
import { Edit as GeneratedEdit } from "./pages/edit";
import { List as GeneratedList } from "./pages/list";

/** The generated list page, unless the module replaces the whole page. */
export const List = ({ children }: PropsWithChildren) => {
    const { resource } = useResource();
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
    const { resource } = useResource();
    const Override = getModuleOverride(resource?.name)?.Create;
    return Override ? <Override /> : <GeneratedCreate />;
};

export const Edit = () => {
    const { resource } = useResource();
    const Override = getModuleOverride(resource?.name)?.Edit;
    return Override ? <Override /> : <GeneratedEdit />;
};
