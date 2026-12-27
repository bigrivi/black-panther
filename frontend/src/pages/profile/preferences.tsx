import { useColorModeContext } from "@/contexts";
import { useTabsContext } from "@/contexts/tabs";
import {
    Box,
    ButtonBase,
    Card,
    CardContent,
    Stack,
    Switch,
    Typography,
} from "@mui/material";
import { useTranslate } from "@refinedev/core";

export const ProfilePreferences = () => {
    const t = useTranslate();
    const { primaryColor, setPrimaryColor, primaryColors } =
        useColorModeContext();
    const { enabled, setEnabled } = useTabsContext();

    return (
        <Stack spacing={2}>
            <Card variant="outlined">
                <CardContent>
                    <Typography variant="subtitle1" gutterBottom>
                        {t("profile.preferences.primaryColor")}
                    </Typography>
                    <Stack
                        direction="row"
                        spacing={1.5}
                        flexWrap="wrap"
                        useFlexGap
                    >
                        <ButtonBase
                            onClick={() => setPrimaryColor("")}
                            sx={{
                                width: 36,
                                height: 36,
                                borderRadius: "50%",
                                border: 2,
                                borderColor: (theme) =>
                                    primaryColor === ""
                                        ? theme.palette.text.primary
                                        : theme.palette.divider,
                                color: "text.secondary",
                                fontSize: 12,
                            }}
                        >
                            {t("profile.preferences.default")}
                        </ButtonBase>
                        {primaryColors.map((color) => (
                            <ButtonBase
                                key={color}
                                onClick={() => setPrimaryColor(color)}
                                aria-label={color}
                                sx={{
                                    width: 36,
                                    height: 36,
                                    borderRadius: "50%",
                                    backgroundColor: color,
                                    outline: 2,
                                    outlineOffset: 2,
                                    outlineStyle:
                                        primaryColor === color
                                            ? "solid"
                                            : "none",
                                    outlineColor: (theme) =>
                                        theme.palette.text.primary,
                                }}
                            />
                        ))}
                    </Stack>
                </CardContent>
            </Card>
            <Card variant="outlined">
                <CardContent>
                    <Box
                        sx={{
                            display: "flex",
                            alignItems: "center",
                            justifyContent: "space-between",
                        }}
                    >
                        <Box>
                            <Typography variant="subtitle1">
                                {t("profile.preferences.tabs")}
                            </Typography>
                            <Typography variant="body2" color="text.secondary">
                                {t("profile.preferences.tabsHint")}
                            </Typography>
                        </Box>
                        <Switch
                            checked={enabled}
                            onChange={(event) =>
                                setEnabled(event.target.checked)
                            }
                        />
                    </Box>
                </CardContent>
            </Card>
        </Stack>
    );
};
