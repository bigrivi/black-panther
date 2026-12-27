import React from "react";
import classNames from "classnames";
import { MenuItem, NavMenu, SubMenu } from "mui-nav-menu";

import ChevronLeft from "@mui/icons-material/ChevronLeft";
import Logout from "@mui/icons-material/Logout";
import Box from "@mui/material/Box";
import Drawer from "@mui/material/Drawer";
import IconButton from "@mui/material/IconButton";
import List from "@mui/material/List";
import Paper from "@mui/material/Paper";
import SvgIcon from "@mui/material/SvgIcon";
import Typography from "@mui/material/Typography";
import {
    CanAccess,
    type TreeMenuItem,
    useIsExistAuthentication,
    useLink,
    useLogout,
    useMenu,
    useRefineOptions,
    useTranslate,
    useWarnAboutChange,
} from "@refinedev/core";
import {
    RefineThemedLayoutSiderProps,
    useThemedLayoutContext,
} from "@refinedev/mui";

import useStyles from "./styles";

/**
 * Sider title with a single anchor. `@refinedev/mui`'s ThemedTitle nests an
 * MUI Link inside the router Link, which React flags as invalid <a> nesting.
 */
const SiderTitle: React.FC<{ collapsed?: boolean }> = ({ collapsed }) => {
    const Link = useLink();
    const {
        title: { icon, text } = {},
    } = useRefineOptions();
    return (
        <Link
            to="/"
            style={{
                textDecoration: "none",
                display: "flex",
                alignItems: "center",
                gap: "12px",
            }}
        >
            <SvgIcon
                sx={{ height: "24px", width: "24px" }}
                color="primary"
            >
                {icon}
            </SvgIcon>
            {!collapsed && (
                <Typography
                    variant="h6"
                    fontWeight={700}
                    color="text.primary"
                    fontSize="inherit"
                    textOverflow="ellipsis"
                    overflow="hidden"
                >
                    {text}
                </Typography>
            )}
        </Link>
    );
};

export const AppSider: React.FC<RefineThemedLayoutSiderProps> = ({
    Title: TitleFromProps,
    meta,
}) => {
    const {
        siderCollapsed,
        setSiderCollapsed,
        mobileSiderOpen,
        setMobileSiderOpen,
    } = useThemedLayoutContext();

    const drawerWidth = () => {
        if (siderCollapsed) return 77;
        return 240;
    };

    const t = useTranslate();
    const Link = useLink();
    const { classes } = useStyles();

    const { menuItems, selectedKey, defaultOpenKeys } = useMenu({ meta });
    const isExistAuthentication = useIsExistAuthentication();
    const { warnWhen, setWarnWhen } = useWarnAboutChange();
    const { mutate: mutateLogout } = useLogout();
    const RenderToTitle = TitleFromProps ?? SiderTitle;

    const selectedKeyByPath = selectedKey
        .split("/")
        .filter((item) => item)
        .reduce((prev, item) => {
            return [...prev, [...prev, item].join("/")];
        }, [])
        .map((item) => "/" + item);

    const renderTreeView = (tree: TreeMenuItem[], selectedKey?: string) => {
        return tree.map((item: TreeMenuItem) => {
            const { icon, route, name, children, meta, label } = item;
            const itemLabel = label ?? meta?.label ?? name;
            if (children.length > 0) {
                return (
                    <CanAccess
                        key={item.key}
                        resource={name}
                        action="list"
                        params={{
                            resource: item,
                        }}
                    >
                        <SubMenu
                            id={item.key!}
                            icon={icon}
                            label={itemLabel}
                        >
                            {renderTreeView(children, selectedKey)}
                        </SubMenu>
                    </CanAccess>
                );
            }

            return (
                <CanAccess
                    key={item.key}
                    resource={name}
                    action="list"
                    params={{ resource: item }}
                >
                    <MenuItem
                        link={route}
                        id={item.key!}
                        icon={icon}
                        label={itemLabel}
                    />
                </CanAccess>
            );
        });
    };

    const handleLogout = () => {
        if (warnWhen) {
            const confirm = window.confirm(
                t(
                    "warnWhenUnsavedChanges",
                    "Are you sure you want to leave? You have unsaved changes."
                )
            );

            if (confirm) {
                setWarnWhen(false);
                mutateLogout();
            }
        } else {
            mutateLogout();
        }
    };

    const logout = isExistAuthentication && (
        <MenuItem
            onClick={handleLogout}
            id="logout"
            icon={<Logout />}
            label={t("buttons.logout")}
        />
    );

    const items = renderTreeView(menuItems, selectedKey);

    const renderSider = () => {
        return (
            <div className={classNames(classes.sidebar)}>
                <NavMenu
                    mode="inline"
                    linkComponent={Link}
                    popperClassName={classes.popup}
                    selectedIds={selectedKeyByPath}
                    defaultOpenIds={defaultOpenKeys}
                    collapsed={siderCollapsed}
                    rootClassName={classes.menu}
                    elevation={10}
                    inlineIndent={{
                        base: 36,
                        step: 20,
                    }}
                >
                    {items}
                    {logout}
                </NavMenu>
            </div>
        );
    };

    const drawer = (
        <List
            disablePadding
            sx={{
                flexGrow: 1,
                paddingTop: "16px",
            }}
        >
            {renderSider()}
        </List>
    );

    return (
        <>
            <Box
                sx={{
                    width: { xs: drawerWidth() },
                    display: {
                        xs: "none",
                        md: "block",
                    },
                    transition: "width 0.3s ease",
                }}
            />
            <Box
                component="nav"
                sx={{
                    position: "fixed",
                    zIndex: 1101,
                    width: { sm: drawerWidth() },
                    display: "flex",
                }}
            >
                <Drawer
                    variant="temporary"
                    elevation={2}
                    open={mobileSiderOpen}
                    onClose={() => setMobileSiderOpen(false)}
                    ModalProps={{
                        keepMounted: true, // Better open performance on mobile.
                    }}
                    sx={{
                        display: {
                            sm: "block",
                            md: "none",
                        },
                    }}
                >
                    <Box
                        sx={{
                            width: drawerWidth(),
                        }}
                    >
                        <Box
                            sx={{
                                height: 64,
                                display: "flex",
                                alignItems: "center",
                                paddingLeft: "16px",
                                fontSize: "14px",
                            }}
                        >
                            <RenderToTitle collapsed={false} />
                        </Box>
                        {drawer}
                    </Box>
                </Drawer>
                <Drawer
                    variant="permanent"
                    sx={{
                        display: { xs: "none", md: "block" },
                        "& .MuiDrawer-paper": {
                            width: drawerWidth(),
                            overflow: "hidden",
                            transition:
                                "width 200ms cubic-bezier(0.4, 0, 0.6, 1) 0ms",
                        },
                    }}
                    open
                >
                    <Paper
                        elevation={0}
                        sx={{
                            fontSize: "14px",
                            width: "100%",
                            height: 64,
                            display: "flex",
                            flexShrink: 0,
                            alignItems: "center",
                            justifyContent: siderCollapsed
                                ? "center"
                                : "space-between",
                            paddingLeft: siderCollapsed ? 0 : "16px",
                            paddingRight: siderCollapsed ? 0 : "8px",
                            variant: "outlined",
                            borderRadius: 0,
                            borderBottom: (theme) =>
                                `1px solid ${theme.palette.action.focus}`,
                        }}
                    >
                        <RenderToTitle collapsed={siderCollapsed} />
                        {!siderCollapsed && (
                            <IconButton
                                size="small"
                                onClick={() => setSiderCollapsed(true)}
                            >
                                {<ChevronLeft />}
                            </IconButton>
                        )}
                    </Paper>
                    <Box
                        sx={{
                            flexGrow: 1,
                            overflowX: "hidden",
                            overflowY: "auto",
                        }}
                    >
                        {drawer}
                    </Box>
                </Drawer>
            </Box>
        </>
    );
};
