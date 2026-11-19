import { MRT_ColumnDef } from "material-react-table";

import { defaultDataTimeFormat } from "@/constants";
import { ISession } from "@/interfaces";
import { Logout } from "@mui/icons-material";
import { Chip, IconButton } from "@mui/material";
import { DateField } from "@refinedev/mui";

type Translate = (key: string) => string;

interface SessionColumnOptions {
    /** Administrators see whose session it is; a user already knows. */
    showUser?: boolean;
    /** Omit to render no action column. */
    onKick?: (sid: string) => void;
}

const timeColumn = (
    key: "login_time" | "last_seen",
    header: string
): MRT_ColumnDef<ISession> => ({
    accessorKey: key,
    header,
    size: 190,
    Cell: function render({ row }) {
        return (
            <DateField
                value={row.original[key]}
                format={defaultDataTimeFormat}
            />
        );
    },
});

/** Column definitions shared by the profile tab and the admin page. */
export const sessionColumns = (
    t: Translate,
    { showUser = false, onKick }: SessionColumnOptions = {}
): MRT_ColumnDef<ISession>[] => {
    const columns: MRT_ColumnDef<ISession>[] = [
        timeColumn("login_time", t("logs.fields.loginTime")),
    ];
    if (showUser) {
        columns.push({
            accessorKey: "user_name",
            header: t("logs.fields.userName"),
            size: 160,
            Cell: function render({ row }) {
                return row.original.user_name ?? row.original.login_name ?? "";
            },
        });
    }
    columns.push(
        { accessorKey: "ip", header: t("logs.fields.ip"), size: 150 },
        { accessorKey: "browser", header: t("logs.fields.browser"), size: 140 },
        { accessorKey: "os", header: t("logs.fields.os"), size: 130 },
        { accessorKey: "device", header: t("logs.fields.device"), size: 130 },
        timeColumn("last_seen", t("sessions.fields.lastSeen"))
    );
    if (onKick) {
        columns.push({
            accessorKey: "actions",
            header: t("table.actions"),
            enableSorting: false,
            size: 120,
            Cell: function render({ row }) {
                // Revoking the session you are browsing with would just log
                // you out, so it is shown as a marker instead.
                if (row.original.current) {
                    return (
                        <Chip
                            size="small"
                            color="primary"
                            label={t("sessions.current")}
                        />
                    );
                }
                return (
                    <IconButton
                        color="error"
                        title={t("sessions.kick")}
                        onClick={() => onKick(row.original.sid)}
                    >
                        <Logout fontSize="small" />
                    </IconButton>
                );
            },
        });
    }
    return columns;
};
