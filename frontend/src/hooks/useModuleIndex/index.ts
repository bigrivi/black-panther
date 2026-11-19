import { useEffect, useState } from "react";
import { AxiosInstance } from "axios";

import type { ModuleEntry } from "@/resources";

import { API_URL } from "../../constants";

/**
 * Backend CRUD modules the current user may list.
 *
 * Fetched before `Refine` mounts (it feeds the `resources` prop), so it uses
 * the axios instance directly like the auth provider does. Keyed on the user
 * id: `/user/me` returns a new object on every check, and refetching the index
 * on each navigation would reset the menu.
 */
export const useModuleIndex = (
    axiosInstance: AxiosInstance,
    userId?: number
): ModuleEntry[] => {
    const [modules, setModules] = useState<ModuleEntry[]>([]);

    useEffect(() => {
        if (!userId) {
            setModules([]);
            return;
        }
        let cancelled = false;
        axiosInstance
            .get(`${API_URL}/schema`)
            .then(({ data }) => {
                if (!cancelled) setModules(data ?? []);
            })
            .catch(() => {
                // A failed index only hides the business menu, never blocks the app.
                if (!cancelled) setModules([]);
            });
        return () => {
            cancelled = true;
        };
    }, [axiosInstance, userId]);

    return modules;
};
