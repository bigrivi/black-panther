import { type ReactNode, useMemo, useState } from "react";

import { pagePath, useTabsContext } from "@/contexts/tabs";
import CloseIcon from "@mui/icons-material/Close";
import GridViewIcon from "@mui/icons-material/GridView";
import MoreVertIcon from "@mui/icons-material/MoreVert";
import RefreshIcon from "@mui/icons-material/Refresh";
import Box from "@mui/material/Box";
import ButtonBase from "@mui/material/ButtonBase";
import IconButton from "@mui/material/IconButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { useMenu, useTranslate } from "@refinedev/core";

type MenuNode = { route?: string; label?: ReactNode; children?: MenuNode[] };

/** Tab labels come from the sider; a page outside the menu shows its path. */
function collectLabels(items: MenuNode[], map: Map<string, ReactNode>) {
    for (const item of items) {
        if (item.route) map.set(pagePath(item.route), item.label);
        if (item.children) collectLabels(item.children, map);
    }
    return map;
}

export const TabsBar: React.FC = () => {
    const { enabled, tabs, activePath, close, closeOthers, refresh, select } =
        useTabsContext();
    const { menuItems } = useMenu();
    const t = useTranslate();
    const [menuAnchor, setMenuAnchor] = useState<HTMLElement | null>(null);

    const labels = useMemo(
        () => collectLabels(menuItems as MenuNode[], new Map()),
        [menuItems]
    );

    if (!enabled || tabs.length === 0) return null;

    return (
        <Box
            sx={{
                // Stick under the fixed app bar so tabs stay reachable on
                // long pages instead of scrolling away with the content.
                position: "sticky",
                top: { xs: 56, sm: 64 },
                zIndex: 1100,
                display: "flex",
                alignItems: "center",
                gap: 0.5,
                px: 2,
                py: 0.75,
                borderBottom: (theme) => `1px solid ${theme.palette.divider}`,
                backgroundColor: (theme) => theme.palette.background.paper,
            }}
        >
            <GridViewIcon
                fontSize="small"
                sx={{ color: "text.secondary", mr: 0.5 }}
            />
            <Box
                sx={{
                    display: "flex",
                    gap: 0.5,
                    overflowX: "auto",
                    flex: 1,
                    scrollbarWidth: "none",
                }}
            >
                {tabs.map((tab) => {
                    const active = tab.path === activePath;
                    return (
                        <ButtonBase
                            key={tab.path}
                            onClick={() => select(tab)}
                            sx={{
                                display: "flex",
                                alignItems: "center",
                                gap: 0.5,
                                px: 1,
                                py: 0.5,
                                borderRadius: 1,
                                whiteSpace: "nowrap",
                                color: active
                                    ? "primary.main"
                                    : "text.secondary",
                                backgroundColor: active
                                    ? "action.selected"
                                    : "transparent",
                                "&:hover": { backgroundColor: "action.hover" },
                            }}
                        >
                            <Typography variant="body2" component="span">
                                {labels.get(tab.path) ?? tab.path}
                            </Typography>
                            <Tooltip title={t("tabs.close")}>
                                <CloseIcon
                                    fontSize="inherit"
                                    onClick={(event) => {
                                        // Do not select the tab while closing it.
                                        event.stopPropagation();
                                        close(tab.path);
                                    }}
                                    sx={{
                                        "&:hover": { color: "text.primary" },
                                    }}
                                />
                            </Tooltip>
                        </ButtonBase>
                    );
                })}
            </Box>
            <IconButton
                size="small"
                onClick={(event) => setMenuAnchor(event.currentTarget)}
            >
                <MoreVertIcon fontSize="small" />
            </IconButton>
            <Menu
                anchorEl={menuAnchor}
                open={Boolean(menuAnchor)}
                onClose={() => setMenuAnchor(null)}
            >
                <MenuItem
                    onClick={() => {
                        refresh();
                        setMenuAnchor(null);
                    }}
                >
                    <ListItemIcon>
                        <RefreshIcon fontSize="small" />
                    </ListItemIcon>
                    {t("tabs.refresh")}
                </MenuItem>
                <MenuItem
                    onClick={() => {
                        closeOthers();
                        setMenuAnchor(null);
                    }}
                >
                    <ListItemIcon>
                        <CloseIcon fontSize="small" />
                    </ListItemIcon>
                    {t("tabs.closeOthers")}
                </MenuItem>
            </Menu>
        </Box>
    );
};
