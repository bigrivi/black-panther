import { useState } from "react";

import { RefineListView } from "@/components/refine-list-view";
import { Box, Tab, Tabs } from "@mui/material";
import { useTranslate } from "@refinedev/core";

import { ProfileBasicInfo } from "./basic-info";
import { ProfileLoginLogs } from "./login-logs";
import { ProfilePassword } from "./password";
import { ProfilePreferences } from "./preferences";
import { ProfileSessions } from "./sessions";
import { ProfileTokens } from "./tokens";

const TABS = [
    "basic",
    "password",
    "preferences",
    "loginLogs",
    "sessions",
    "tokens",
] as const;
type TabKey = (typeof TABS)[number];

export const ProfilePage = () => {
    const t = useTranslate();
    const [tab, setTab] = useState<TabKey>("basic");

    return (
        <RefineListView title={t("profile.title")}>
            <Box sx={{ borderBottom: 1, borderColor: "divider", mb: 3 }}>
                <Tabs
                    value={tab}
                    onChange={(_, value: TabKey) => setTab(value)}
                >
                    {TABS.map((key) => (
                        <Tab
                            key={key}
                            value={key}
                            label={t(`profile.tabs.${key}`)}
                        />
                    ))}
                </Tabs>
            </Box>
            {tab === "basic" && <ProfileBasicInfo />}
            {tab === "password" && <ProfilePassword />}
            {tab === "preferences" && <ProfilePreferences />}
            {tab === "loginLogs" && <ProfileLoginLogs />}
            {tab === "sessions" && <ProfileSessions />}
            {tab === "tokens" && <ProfileTokens />}
        </RefineListView>
    );
};
