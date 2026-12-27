import { type ReactNode, useEffect, useMemo, useRef, useState } from "react";

import { pagePath, useTabsContext } from "@/contexts/tabs";
import CloseIcon from "@mui/icons-material/Close";
import ContentCopy from "@mui/icons-material/ContentCopy";
import KeyboardArrowLeft from "@mui/icons-material/KeyboardArrowLeft";
import KeyboardArrowRight from "@mui/icons-material/KeyboardArrowRight";
import MoreVertIcon from "@mui/icons-material/MoreVert";
import OpenInNew from "@mui/icons-material/OpenInNew";
import RefreshIcon from "@mui/icons-material/Refresh";
import Box from "@mui/material/Box";
import IconButton from "@mui/material/IconButton";
import ListItemIcon from "@mui/material/ListItemIcon";
import Menu from "@mui/material/Menu";
import MenuItem from "@mui/material/MenuItem";
import { alpha } from "@mui/material/styles";
import Tooltip from "@mui/material/Tooltip";
import Typography from "@mui/material/Typography";
import { useMenu, useTranslate } from "@refinedev/core";

type MenuNode = {
    route?: string;
    label?: ReactNode;
    icon?: ReactNode;
    children?: MenuNode[];
};

/** Tab labels/icons come from the sider; a page outside the menu shows its path. */
function collectLabels(items: MenuNode[], map: Map<string, ReactNode>) {
    for (const item of items) {
        if (item.route) map.set(pagePath(item.route), item.label);
        if (item.children) collectLabels(item.children, map);
    }
    return map;
}

function collectIcons(items: MenuNode[], map: Map<string, ReactNode>) {
    for (const item of items) {
        if (item.route && item.icon) map.set(pagePath(item.route), item.icon);
        if (item.children) collectIcons(item.children, map);
    }
    return map;
}

export const TabsBar: React.FC = () => {
    const {
        enabled,
        tabs,
        activePath,
        close,
        closeOthersFor,
        closeAll,
        closeSide,
        refreshTab,
        select,
    } = useTabsContext();
    const { menuItems } = useMenu();
    const t = useTranslate();
    const [contextMenu, setContextMenu] = useState<{
        x: number;
        y: number;
        path: string;
    } | null>(null);
    const [hoveredPath, setHoveredPath] = useState<string | null>(null);
    const tabRefs = useRef<Map<string, HTMLElement | null>>(new Map());

    const labels = useMemo(
        () => collectLabels(menuItems as MenuNode[], new Map()),
        [menuItems]
    );
    const icons = useMemo(
        () => collectIcons(menuItems as MenuNode[], new Map()),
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
                px: 1,
                borderBottom: (theme) => `1px solid ${theme.palette.divider}`,
                backgroundColor: (theme) =>
                    theme.palette.background.paper,
            }}
        >
            <Box
                sx={{
                    display: "flex",
                    alignItems: "stretch",
                    gap: 0.5,
                    overflowX: "auto",
                    flex: 1,
                    scrollbarWidth: "none",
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
                            onAuxClick={(event) => {
                                if (event.button === 1) {
                                    close(tab.path);
                                }
                            }}
                            onContextMenu={(event) => {
                                event.preventDefault();
                                setContextMenu({
                                    x: event.clientX,
                                    y: event.clientY,
                                    path: tab.path,
                                });
                            }}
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
                                height: 46,
                                borderRadius: "6px 6px 0 0",
                                borderBottom: (theme) =>
                                    `2px solid ${
                                        active
                                            ? theme.palette.primary.main
                                            : "transparent"
                                    }`,
                                whiteSpace: "nowrap",
                                maxWidth: 240,
                                cursor: "pointer",
                                color: active
                                    ? "primary.main"
                                    : "text.secondary",
                                backgroundColor: (theme) =>
                                    active
                                        ? alpha(
                                              theme.palette.primary.main,
                                              0.08
                                          )
                                        : "transparent",
                                ...(!active && {
                                    "&:hover": {
                                        // background.default is overridden to
                                        // paper white in this theme, which made
                                        // the hover fill invisible; action.hover
                                        // is the visible grey wash instead.
                                        backgroundColor: "action.hover",
                                        color: "text.primary",
                                    },
                                }),
                            }}
                        >
                            <Box
                                component="span"
                                sx={{
                                    display: "flex",
                                    alignItems: "center",
                                    gap: 0.75,
                                    pl: 1.5,
                                    pr: 1,
                                    minWidth: 0,
                                    "& > svg": { fontSize: 16, flexShrink: 0 },
                                }}
                            >
                                {icons.get(tab.path) ?? null}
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
                            </Box>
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
                                        width: 20,
                                        height: 20,
                                        p: 0.25,
                                        mr: 1,
                                        flexShrink: 0,
                                        opacity: showClose ? 1 : 0,
                                        transition: "opacity 0.15s",
                                        color: "inherit",
                                        borderRadius: "50%",
                                        "&:hover": {
                                            backgroundColor: "action.focus",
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
                onClick={(event) => {
                    const rect =
                        event.currentTarget.getBoundingClientRect();
                    setContextMenu({
                        x: Math.max(8, rect.right - 200),
                        y: rect.bottom + 4,
                        path: activePath,
                    });
                }}
            >
                <MoreVertIcon fontSize="small" />
            </IconButton>
            <Menu
                open={contextMenu !== null}
                onClose={() => setContextMenu(null)}
                anchorReference="anchorPosition"
                anchorPosition={
                    contextMenu
                        ? { top: contextMenu.y, left: contextMenu.x }
                        : undefined
                }
                slotProps={{
                    paper: {
                        sx: {
                            minWidth: 200,
                            borderRadius: 1,
                            "& .MuiMenuItem-root": { minHeight: 36 },
                        },
                    },
                }}
            >
                {(() => {
                    const target = tabs.find(
                        (tab) => tab.path === contextMenu?.path
                    );
                    if (!target) {
                        return null;
                    }
                    const index = tabs.indexOf(target);
                    const run = (action: () => void) => () => {
                        setContextMenu(null);
                        action();
                    };
                    return [
                        <MenuItem
                            key="refresh"
                            onClick={run(() => refreshTab(target.path))}
                        >
                            <ListItemIcon>
                                <RefreshIcon fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.refreshTab")}
                        </MenuItem>,
                        <MenuItem
                            key="close"
                            onClick={run(() => close(target.path))}
                        >
                            <ListItemIcon>
                                <CloseIcon fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.closeTab")}
                        </MenuItem>,
                        <MenuItem
                            key="close-others"
                            disabled={tabs.length <= 1}
                            onClick={run(() => closeOthersFor(target.path))}
                        >
                            <ListItemIcon>
                                <CloseIcon fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.closeOthersTab")}
                        </MenuItem>,
                        <MenuItem
                            key="close-left"
                            disabled={index <= 0}
                            onClick={run(() =>
                                closeSide(target.path, "left")
                            )}
                        >
                            <ListItemIcon>
                                <KeyboardArrowLeft fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.closeLeft")}
                        </MenuItem>,
                        <MenuItem
                            key="close-right"
                            disabled={index >= tabs.length - 1}
                            onClick={run(() =>
                                closeSide(target.path, "right")
                            )}
                        >
                            <ListItemIcon>
                                <KeyboardArrowRight fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.closeRight")}
                        </MenuItem>,
                        <MenuItem
                            key="close-all"
                            disabled={tabs.length === 0}
                            onClick={run(() => closeAll())}
                        >
                            <ListItemIcon>
                                <CloseIcon fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.closeAll")}
                        </MenuItem>,
                        <MenuItem
                            key="open-new"
                            onClick={run(() =>
                                window.open(target.href, "_blank", "noopener")
                            )}
                        >
                            <ListItemIcon>
                                <OpenInNew fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.openNewWindow")}
                        </MenuItem>,
                        <MenuItem
                            key="copy"
                            onClick={run(() => {
                                void navigator.clipboard
                                    ?.writeText(target.href)
                                    .catch(() => undefined);
                            })}
                        >
                            <ListItemIcon>
                                <ContentCopy fontSize="small" />
                            </ListItemIcon>
                            {t("tabs.copyPath")}
                        </MenuItem>,
                    ];
                })()}
            </Menu>
        </Box>
    );
};
