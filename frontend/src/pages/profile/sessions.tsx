import { useMemo } from "react";
import { MaterialReactTable } from "material-react-table";

import { Paper } from "@/components";
import { useKickSession, useTable } from "@/hooks";
import { ISession } from "@/interfaces";
import { sessionColumns } from "@/pages/online-users/session-columns";
import { useTranslate } from "@refinedev/core";

const sessionUrl = (sid: string) => `auth/sessions/${sid}`;

/**
 * The caller's own login sessions, one row per device.
 *
 * The endpoint returns a plain list (a user has a handful of devices), so
 * pagination is off.
 */
export const ProfileSessions = () => {
    const t = useTranslate();
    const kickSession = useKickSession("auth/sessions", sessionUrl);
    const columns = useMemo(
        () => sessionColumns(t, { onKick: kickSession }),
        [t, kickSession]
    );

    const table = useTable<ISession>({
        refineCoreProps: { resource: "auth/sessions", pagination: { mode: "off" } },
        columns,
        enableColumnFilters: false,
        enableSorting: false,
        // The endpoint returns every session at once, so there is nothing to page.
        enablePagination: false,
    });

    return (
        <Paper>
            <MaterialReactTable table={table} />
        </Paper>
    );
};
