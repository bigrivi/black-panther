import { useMemo } from "react";
import { MaterialReactTable } from "material-react-table";

import { Paper } from "@/components";
import { RefineListView } from "@/components/refine-list-view";
import { useTable } from "@/hooks";
import { ILoginLog } from "@/interfaces";
import { useTranslate } from "@refinedev/core";
import { RefreshButton } from "@refinedev/mui";

import { loginLogColumns } from "./login-log-columns";

export const LoginLogList = () => {
    const t = useTranslate();
    const columns = useMemo(() => loginLogColumns(t), [t]);

    const {
        refineCore: { tableQuery },
        ...table
    } = useTable<ILoginLog>({
        refineCoreProps: { resource: "login_log" },
        columns,
    });

    return (
        <RefineListView
            headerButtons={() => [
                <RefreshButton
                    key={"refresh"}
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
