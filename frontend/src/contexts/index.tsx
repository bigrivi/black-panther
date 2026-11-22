import React, {
    createContext,
    type PropsWithChildren,
    useContext,
    useEffect,
    useMemo,
    useState,
} from "react";

import { createTheme, ThemeProvider } from "@mui/material/styles";

import {
    DarkThemeWithResponsiveFontSizes as DarkTheme,
    LightThemeWithResponsiveFontSizes as LightTheme,
    PRIMARY_COLORS,
} from "../theme";

const PRIMARY_COLOR_KEY = "primaryColor";

type ColorModeContextType = {
    mode: string;
    setMode: () => void;
    /** Empty string means "keep the theme default". */
    primaryColor: string;
    setPrimaryColor: (color: string) => void;
    /** Presets offered in the profile preferences. */
    primaryColors: readonly string[];
};

export const ColorModeContext = createContext<ColorModeContextType>(
    {} as ColorModeContextType
);

export const ColorModeContextProvider: React.FC<PropsWithChildren> = ({
    children,
}) => {
    const colorModeFromLocalStorage = localStorage.getItem("colorMode");
    const isSystemPreferenceDark = window?.matchMedia(
        "(prefers-color-scheme: dark)"
    ).matches;

    const systemPreference = isSystemPreferenceDark ? "dark" : "light";
    const [mode, setMode] = useState(
        colorModeFromLocalStorage || systemPreference
    );
    const [primaryColor, setPrimaryColorState] = useState(
        () => localStorage.getItem(PRIMARY_COLOR_KEY) ?? ""
    );

    useEffect(() => {
        window.localStorage.setItem("colorMode", mode);
    }, [mode]);

    const setColorMode = () => {
        if (mode === "light") {
            setMode("dark");
        } else {
            setMode("light");
        }
    };

    const setPrimaryColor = (color: string) => {
        if (color) {
            localStorage.setItem(PRIMARY_COLOR_KEY, color);
        } else {
            localStorage.removeItem(PRIMARY_COLOR_KEY);
        }
        setPrimaryColorState(color);
    };

    const theme = useMemo(() => {
        const base = mode === "light" ? LightTheme : DarkTheme;
        if (!primaryColor) return base;
        return createTheme(base, {
            palette: { primary: { main: primaryColor } },
        });
    }, [mode, primaryColor]);

    return (
        <ColorModeContext.Provider
            value={{
                setMode: setColorMode,
                mode,
                primaryColor,
                setPrimaryColor,
                primaryColors: PRIMARY_COLORS,
            }}
        >
            <ThemeProvider theme={theme}>{children}</ThemeProvider>
        </ColorModeContext.Provider>
    );
};

export const useColorModeContext = () => {
    const context = useContext(ColorModeContext);

    if (context === undefined) {
        throw new Error(
            "useColorModeContext must be used within a ConfigProvider"
        );
    }

    return context;
};
