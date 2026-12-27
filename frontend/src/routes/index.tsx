import { PropsWithChildren } from "react";
import { Outlet, Route, Routes, useLocation } from "react-router";

import { AppSider, Header, PageLoading, TabsBar } from "@/components";
import { Create, Edit, List } from "@/components/crud";
import { TabsContextProvider } from "@/contexts/tabs";
import { appModules } from "@/modules/registry";
import { AnnouncementList } from "@/pages/announcements";
import { AttachmentFileList } from "@/pages/attachments";
import { DashboardPage } from "@/pages/dashboard";
import { DeptCreate, DeptEdit, DeptList } from "@/pages/departments";
import { EnumCreate, EnumEdit, EnumList } from "@/pages/enums";
import { JobList } from "@/pages/jobs";
import { LoginPage } from "@/pages/login";
import { MenuList } from "@/pages/menus";
import { MonitorPage } from "@/pages/monitor";
import { OnlineUserList } from "@/pages/online-users";
import {
    ParameterCreate,
    ParameterEdit,
    ParameterList,
} from "@/pages/parameter";
import { PolicyPage } from "@/pages/policy";
import { PositionCreate, PositionEdit, PositionList } from "@/pages/positions";
import { ProfilePage } from "@/pages/profile";
import { ResourceCreate, ResourceEdit, ResourceList } from "@/pages/resources";
import { RoleCreate, RoleEdit, RoleList } from "@/pages/roles";
import { UserCreate, UserEdit, UserList } from "@/pages/users";
import { Authenticated, CanAccess } from "@refinedev/core";
import { ErrorComponent, ThemedLayout } from "@refinedev/mui";
import { CatchAllNavigate, NavigateToResource } from "@refinedev/react-router";

/** ":resource" capture names declared by frontend module routes. */
const moduleRouteParam = (pathname: string): string | undefined => {
    for (const module of appModules) {
        for (const route of module.routes ?? []) {
            const pattern = new RegExp(
                "^" +
                    route.path.replace(
                        /:([^/]+)/g,
                        "(?<$1>[^/]+)"
                    ) +
                    "$"
            );
            const match = pattern.exec(pathname);
            if (match?.groups?.resource) {
                return match.groups.resource;
            }
        }
    }
    return undefined;
};

/**
 * Page-level access gate. Refine v5 cannot derive the resource for custom
 * module routes (e.g. `/:resource/recycle`), so name it explicitly there;
 * all other routes keep the route-derived behaviour.
 */
const AccessGate = ({ children }: PropsWithChildren) => {
    const { pathname } = useLocation();
    const resource = moduleRouteParam(pathname);
    return (
        <CanAccess
            resource={resource}
            action="list"
            onUnauthorized={({ resource: denied, reason, action, params }) => {
                console.log(params);
                console.warn(
                    `You cannot access ${denied}-${params} resource with ${action} action because ${reason}`
                );
            }}
        >
            {children}
        </CanAccess>
    );
};

export const AppRoutes = () => {
    return (
        <Routes>
            <Route
                element={
                    <Authenticated
                        key="authenticated-inner"
                        loading={<PageLoading />}
                        fallback={<CatchAllNavigate to="/login" />}
                    >
                        <AccessGate>
                            <TabsContextProvider>
                                <ThemedLayout
                                    Header={Header}
                                    Sider={AppSider}
                                >
                                    {/* <Box
                                                        sx={{
                                                            maxWidth: "1200px",
                                                            marginLeft: "auto",
                                                            marginRight: "auto",
                                                        }}
                                                    > */}
                                    <TabsBar />
                                    <Outlet />
                                    {/* </Box> */}
                                </ThemedLayout>
                            </TabsContextProvider>
                        </AccessGate>
                    </Authenticated>
                }
            >
                <Route index element={<DashboardPage />} />

                <Route
                    path="/roles"
                    element={
                        <RoleList>
                            <Outlet />
                        </RoleList>
                    }
                >
                    <Route path="create" element={<RoleCreate />} />
                    <Route path="edit/:id" element={<RoleEdit />} />
                </Route>

                <Route
                    path="/users"
                    element={
                        <UserList>
                            <Outlet />
                        </UserList>
                    }
                >
                    <Route path="create" element={<UserCreate />} />
                    <Route path="edit/:id" element={<UserEdit />} />
                </Route>

                <Route
                    path="/positions"
                    element={
                        <PositionList>
                            <Outlet />
                        </PositionList>
                    }
                >
                    <Route path="create" element={<PositionCreate />} />
                    <Route path="edit/:id" element={<PositionEdit />} />
                </Route>

                <Route
                    path="/departments"
                    element={
                        <DeptList>
                            <Outlet />
                        </DeptList>
                    }
                >
                    <Route path="create" element={<DeptCreate />} />
                    <Route path="edit/:id" element={<DeptEdit />} />
                </Route>
                <Route
                    path="/resources"
                    element={
                        <ResourceList>
                            <Outlet />
                        </ResourceList>
                    }
                >
                    <Route path="create" element={<ResourceCreate />} />

                    <Route path="edit/:id" element={<ResourceEdit />} />
                </Route>

                <Route path="/policy" element={<PolicyPage />} />

                <Route path="/profile" element={<ProfilePage />} />

                <Route path="/online-users" element={<OnlineUserList />} />

                <Route path="/attachments" element={<AttachmentFileList />} />

                <Route path="/jobs" element={<JobList />} />

                <Route path="/announcements" element={<AnnouncementList />} />

                <Route path="/monitor" element={<MonitorPage />} />

                <Route
                    path="/menu"
                    element={
                        <MenuList>
                            <Outlet />
                        </MenuList>
                    }
                >
                    <Route path="create" element={<Create />} />
                    <Route path="edit/:id" element={<Edit />} />
                </Route>

                <Route
                    path="/enums"
                    element={
                        <EnumList>
                            <Outlet />
                        </EnumList>
                    }
                >
                    <Route path="create" element={<EnumCreate />} />
                    <Route path="edit/:id" element={<EnumEdit />} />
                </Route>

                <Route
                    path="/parameters"
                    element={
                        <ParameterList>
                            <Outlet />
                        </ParameterList>
                    }
                >
                    <Route path="create" element={<ParameterCreate />} />
                    <Route path="edit/:id" element={<ParameterEdit />} />
                </Route>

                {appModules.flatMap((module) =>
                    (module.routes ?? []).map((route) => (
                        <Route
                            key={route.path}
                            path={route.path}
                            element={route.element}
                        />
                    ))
                )}

                <Route
                    path="/:resource"
                    element={
                        <List>
                            <Outlet />
                        </List>
                    }
                >
                    <Route path="create" element={<Create />} />
                    <Route path="edit/:id" element={<Edit />} />
                </Route>

                <Route path="*" element={<ErrorComponent />} />
            </Route>
            <Route
                element={
                    <Authenticated
                        key="authenticated-outer"
                        fallback={<Outlet />}
                    >
                        <NavigateToResource />
                    </Authenticated>
                }
            >
                <Route path="/login" element={<LoginPage />} />
            </Route>
        </Routes>
    );
};
