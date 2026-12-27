import { useMemo } from "react";
import { MaterialReactTable } from "material-react-table";

import { Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { useKickSession, useTable } from "@/hooks";
import { ISession } from "@/interfaces";
import { useTranslate } from "@refinedev/core";
import { RefreshButton } from "@refinedev/mui";

import { sessionColumns } from "./session-columns";

const sessionUrl = (sid: string) => `online_user/${sid}`;

/** Every live login session; an administrator can force one offline. */
export const OnlineUserList = () => {
    const t = useTranslate();
    const kickSession = useKickSession("online_user", sessionUrl);
    const columns = useMemo(
        () => sessionColumns(t, { showUser: true, onKick: kickSession }),
        [t, kickSession]
    );

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable<ISession>({
        refineCoreProps: { resource: "online_user" },
        columns,
        enableColumnFilters: false,
        enableSorting: false,
    });

    return (
        <RefineListView
            headerButtons={() => [
                <RefreshButton
                    key="refresh"
                    onClick={() => tableQuery.refetch()}
                />,
            ]}
        >
            <Paper>
                <MaterialReactTable table={table} />
            </Paper>
        </RefineListView>
    );
};
