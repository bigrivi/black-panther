import { useState } from "react";
import { MaterialReactTable } from "material-react-table";

import { Paper } from "@/components";
import { useTable } from "@/hooks";
import { ILoginLog } from "@/interfaces";
import { loginLogColumns } from "@/modules/logs/login-log-columns";
import { useTranslate } from "@refinedev/core";

/**
 * The caller's own login history.
 *
 * The endpoint is `/user/me/login_logs`, so it needs no `login_log:list`
 * permission; filtering and sorting are off because the endpoint ignores them.
 */
export const ProfileLoginLogs = () => {
    const t = useTranslate();
    const [columns] = useState(() => loginLogColumns(t));

    const table = useTable<ILoginLog>({
        refineCoreProps: { resource: "user/me/login_logs" },
        columns,
        enableColumnFilters: false,
        enableSorting: false,
    });

    return (
        <Paper>
            <MaterialReactTable table={table} />
        </Paper>
    );
};
