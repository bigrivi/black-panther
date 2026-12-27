import { useEffect, useState } from "react";
import { AxiosInstance } from "axios";

import type { MenuTreeNode } from "@/modules/merge";

import { API_URL } from "../../constants";

/**
 * Permission-filtered sidebar tree from the database (`GET /api/menu/tree`).
 * Empty until seeded; callers fall back to the static resource list.
 * Keyed on the user id like `useModuleIndex`.
 */
export const useMenuTree = (
    axiosInstance: AxiosInstance,
    userId?: number
): MenuTreeNode[] => {
    const [tree, setTree] = useState<MenuTreeNode[]>([]);

    useEffect(() => {
        if (!userId) {
            setTree([]);
            return;
        }
        let cancelled = false;
        axiosInstance
            .get(`${API_URL}/menu/tree`)
            .then(({ data }) => {
                if (!cancelled) setTree(data ?? []);
            })
            .catch(() => {
                // A failed tree only hides the database menu, never blocks the app.
                if (!cancelled) setTree([]);
            });
        return () => {
            cancelled = true;
        };
    }, [axiosInstance, userId]);

    return tree;
};
