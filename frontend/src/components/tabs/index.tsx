import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";

import { pagePath, useTabsContext } from "@/contexts/tabs";
import CloseIcon from "@mui/icons-material/Close";
import MoreVertIcon from "@mui/icons-material/MoreVert";
import RefreshIcon from "@mui/icons-material/Refresh";
import Box from "@mui/material/Box";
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
    const [hoveredPath, setHoveredPath] = useState<string | null>(null);
    const tabRefs = useRef<Map<string, HTMLElement | null>>(new Map());

    const labels = useMemo(
        () => collectLabels(menuItems as MenuNode[], new Map()),
        [menuItems]
    );

    // Keep the active tab in view when switching to an off-screen tab.
    useEffect(() => {
        tabRefs.current
            .get(activePath)
            ?.scrollIntoView({ block: "nearest", inline: "nearest" });
    }, [activePath]);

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
                px: 1.5,
                py: 1,
                borderBottom: (theme) => `1px solid ${theme.palette.divider}`,
                // One layer below the paper app bar (with the content area),
                // so the active tab's paper fill reads as raised above it.
                backgroundColor: (theme) =>
                    theme.palette.background.default,
            }}
        >
            <Box
                sx={{
                    display: "flex",
                    gap: 0.75,
                    overflowX: "auto",
                    flex: 1,
                    scrollbarWidth: "none",
                    maskImage:
                        "linear-gradient(to right, black 0, black calc(100% - 24px), transparent 100%)",
                    WebkitMaskImage:
                        "linear-gradient(to right, black 0, black calc(100% - 24px), transparent 100%)",
                }}
            >
                {tabs.map((tab) => {
                    const active = tab.path === activePath;
                    const showClose = active || hoveredPath === tab.path;
                    return (
                        <Box
                            key={tab.path}
                            ref={(el: HTMLDivElement | null) =>
                                void tabRefs.current.set(tab.path, el)
                            }
                            role="tab"
                            aria-selected={active}
                            tabIndex={0}
                            onClick={() => select(tab)}
                            onMouseEnter={() => setHoveredPath(tab.path)}
                            onMouseLeave={() => setHoveredPath(null)}
                            onKeyDown={(event) => {
                                if (event.key === "Enter" || event.key === " ") {
                                    event.preventDefault();
                                    select(tab);
                                }
                            }}
                            sx={{
                                display: "flex",
                                alignItems: "center",
                                height: 28,
                                pl: 1.5,
                                pr: 0.5,
                                borderRadius: 2,
                                whiteSpace: "nowrap",
                                maxWidth: 200,
                                cursor: "pointer",
                                color: active
                                    ? "primary.main"
                                    : "text.secondary",
                                backgroundColor: (theme) =>
                                    active
                                        ? theme.palette.mode === "dark"
                                            ? theme.palette.action.selected
                                            : theme.palette.background.paper
                                        : "transparent",
                                boxShadow: active
                                    ? (theme) =>
                                          `inset 0 -3px 0 ${theme.palette.primary.main}, ${theme.shadows[1]}`
                                    : "none",
                                ...(!active && {
                                    "&:hover": {
                                        backgroundColor: "action.hover",
                                        color: "text.primary",
                                    },
                                }),
                            }}
                        >
                            <Typography
                                variant="body2"
                                component="span"
                                sx={{
                                    fontWeight: active ? 600 : 400,
                                    overflow: "hidden",
                                    textOverflow: "ellipsis",
                                }}
                            >
                                {labels.get(tab.path) ?? tab.path}
                            </Typography>
                            <Tooltip title={t("tabs.close")}>
                                <IconButton
                                    size="small"
                                    aria-label={t("tabs.close")}
                                    onClick={(event) => {
                                        // Do not select the tab while closing it.
                                        event.stopPropagation();
                                        close(tab.path);
                                    }}
                                    sx={{
                                        width: 24,
                                        height: 24,
                                        p: 0.5,
                                        ml: 0.25,
                                        flexShrink: 0,
                                        visibility: showClose
                                            ? "visible"
                                            : "hidden",
                                        color: "inherit",
                                        "&:hover": {
                                            backgroundColor: "action.selected",
                                            color: "text.primary",
                                        },
                                    }}
                                >
                                    <CloseIcon sx={{ fontSize: 16 }} />
                                </IconButton>
                            </Tooltip>
                        </Box>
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
