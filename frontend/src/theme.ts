import { createTheme, responsiveFontSizes } from "@mui/material/styles";
import { RefineThemes } from "@refinedev/mui";
const components = {
    MuiChip: {
        styleOverrides: {
            labelSmall: {
                lineHeight: "18px",
            },
        },
    },
    MuiButton: {
        styleOverrides: {
            root: {
                textTransform: "none",
            },
        },
    },
    MuiTextField: {
        styleOverrides: {
            root: {
                "& .MuiInputLabel-root": {
                    top: -5,
                },
            },
        },
    },
    MuiOutlinedInput: {
        styleOverrides: {
            input: {
                padding: "9px 12px",
                "&.MuiInputBase-inputSizeSmall": {
                    padding: "6px 8px",
                },
            },
            root: {
                borderRadius: "6px",
                "&.MuiInputBase-multiline": {
                    padding: 0,
                    textarea: {
                        minHeight: 70,
                    },
                },
            },
        },
    },
    MuiAutocomplete: {
        styleOverrides: {
            root: {
                "& .MuiOutlinedInput-root": {
                    padding: "5px 30px 5px 8px",
                    minHeight: 41,
                    boxSizing: "border-box",
                    display: "flex",
                    gap: 4,
                    "& .MuiChip-root": {
                        maxHeight: 27,
                        margin: 0,
                    },
                    "& input": {
                        padding: "0px !important",
                    },
                },
                "& .MuiAutocomplete-option": {
                    padding: 10,
                },
            },
        },
    },
    MuiSelect: {
        styleOverrides: {
            select: () => ({
                padding: "5px 32px 5px 8px",
                display: "flex",
                minHeight: 41,
                boxSizing: "border-box",
                alignItems: "center",
                "& .MuiChip-root": {
                    maxHeight: 27,
                },
            }),
        },
    },
    MuiTypography: {
        defaultProps: {
            variant: "body2",
        },
    },
};
const LightTheme = createTheme({
    ...RefineThemes.Magenta,
    // Type-level workaround: the merged components object unions refinedev's
    // and our style override typings and no longer satisfies MUI's Components
    // type after the dependency refresh; runtime behavior is unchanged.
    components: {
        ...RefineThemes.Magenta.components,
        ...components,
        MuiCssBaseline: {
            styleOverrides: {
                "main.MuiBox-root": {
                    backgroundColor: "#f5f5f5",
                },
                body: {
                    backgroundColor: "#f5f5f5",
                },
            },
        },
    } as typeof RefineThemes.Magenta.components,
});

const DarkTheme = createTheme({
    ...RefineThemes.MagentaDark,
    components: {
        ...RefineThemes.MagentaDark.components,
        ...components,
        MuiCssBaseline: {
            styleOverrides: {
                "main.MuiBox-root": {
                    backgroundColor: "#121212",
                },
                body: {
                    backgroundColor: "#121212",
                },
            },
        },
    } as typeof RefineThemes.MagentaDark.components,
});

const DarkThemeWithResponsiveFontSizes = responsiveFontSizes(DarkTheme);
const LightThemeWithResponsiveFontSizes = responsiveFontSizes(LightTheme);

/** Primary colours offered under profile preferences (P4-15). */
const PRIMARY_COLORS = [
    "#e91e63",
    "#1976d2",
    "#2e7d32",
    "#ed6c02",
    "#7b1fa2",
    "#0288d1",
] as const;

export {
    DarkThemeWithResponsiveFontSizes,
    LightThemeWithResponsiveFontSizes,
    PRIMARY_COLORS,
};
