import { IUser } from "@/interfaces";
import { Card, CardContent, Stack, Typography } from "@mui/material";
import { useGetIdentity, useTranslate } from "@refinedev/core";

/** Placeholder welcome card: no statistics, only what /user/me already returns. */
export const DashboardPage = () => {
    const { data: user } = useGetIdentity<IUser | null>();
    const translate = useTranslate();

    const roles = user?.roles?.map((role) => role.name).join(", ");

    return (
        <Card variant="outlined">
            <CardContent sx={{ p: "32px" }}>
                <Typography component="h1" variant="h5" gutterBottom>
                    {translate("dashboard.welcome", {
                        name: user?.user_name ?? "",
                    })}
                </Typography>
                <Stack spacing={1}>
                    <Typography color="text.secondary">
                        {translate("dashboard.roles", "Roles")}:{" "}
                        {roles || translate("dashboard.none", "None")}
                    </Typography>
                    <Typography color="text.secondary">
                        {translate("dashboard.lastLogin", "Last login")}:{" "}
                        {user?.last_login_date ??
                            translate("dashboard.never", "Never")}
                    </Typography>
                </Stack>
            </CardContent>
        </Card>
    );
};
