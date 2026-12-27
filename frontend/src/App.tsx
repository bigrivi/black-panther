import { useMemo } from "react";
import { useTranslation } from "react-i18next";
import { BrowserRouter } from "react-router";

import { useAccessControlProvider } from "@/hooks/useAccessControlProvider";
import { useAuthProvider } from "@/hooks/useAuthProvider";
import { useMenuTree } from "@/hooks/useMenuTree";
import { useModuleIndex } from "@/hooks/useModuleIndex";
import dataProvider from "@/providers/data-provider";
import { resources } from "@/resources";
import { CssBaseline, GlobalStyles } from "@mui/material";
import { LocalizationProvider } from "@mui/x-date-pickers";
import { AdapterDayjs } from "@mui/x-date-pickers/AdapterDayjs";
import { Refine } from "@refinedev/core";
import { RefineKbar, RefineKbarProvider } from "@refinedev/kbar";
import {
    RefineSnackbarProvider,
    useNotificationProvider,
} from "@refinedev/mui";
import routerBindings, {
    DocumentTitleHandler,
    UnsavedChangesNotifier,
} from "@refinedev/react-router";

import axiosInstance from "./libs/axios";
import { MountPoint } from "./utils/confirm";
import { ColorModeContextProvider } from "./contexts";
import { AppRoutes } from "./routes";

import "./App.css";

const App: React.FC = () => {
    const { t, i18n } = useTranslation();
    const { authProvider, user } = useAuthProvider(axiosInstance);
    const { accessControlProvider } = useAccessControlProvider(user);
    const modules = useModuleIndex(axiosInstance, user?.id);
    const menuTree = useMenuTree(axiosInstance, user?.id);
    // Stable reference: Refine resets routing state when `resources` changes.
    // Labels are baked in, but `t` is re-created on language change.
    const appResources = useMemo(
        () => resources(t, modules, menuTree),
        [t, modules, menuTree]
    );
    const i18nProvider = {
        translate: (
            key: string,
            params?: any,
            defaultMessage?: string
        ): string => {
            if (params && defaultMessage) {
                return t(key, defaultMessage, params) as string;
            } else {
                return t(key, params) as string;
            }
        },
        changeLocale: (lang: string) => i18n.changeLanguage(lang),
        getLocale: () => i18n.language,
    };

    return (
        <BrowserRouter>
            <RefineKbarProvider>
                <LocalizationProvider dateAdapter={AdapterDayjs}>
                    <ColorModeContextProvider>
                        <CssBaseline />
                        <MountPoint />
                        <GlobalStyles
                            styles={{ html: { WebkitFontSmoothing: "auto" } }}
                        />
                        <RefineSnackbarProvider>
                            <Refine
                                i18nProvider={i18nProvider}
                                accessControlProvider={accessControlProvider}
                                dataProvider={dataProvider(axiosInstance)}
                                notificationProvider={useNotificationProvider}
                                routerProvider={routerBindings}
                                authProvider={authProvider}
                                resources={appResources}
                                options={{
                                    syncWithLocation: true,
                                    warnWhenUnsavedChanges: true,
                                    title: {
                                        text: "Black Panther",
                                    },
                                }}
                            >
                                <AppRoutes />
                                <UnsavedChangesNotifier />
                                <DocumentTitleHandler />
                                <RefineKbar />
                            </Refine>
                        </RefineSnackbarProvider>
                    </ColorModeContextProvider>
                </LocalizationProvider>
            </RefineKbarProvider>
        </BrowserRouter>
    );
};

export default App;
