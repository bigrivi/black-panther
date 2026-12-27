import { Outlet, Route, Routes } from "react-router";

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
import { ErrorComponent, ThemedLayoutV2 } from "@refinedev/mui";
import { CatchAllNavigate, NavigateToResource } from "@refinedev/react-router";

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
                        <CanAccess
                            action="list"
                            onUnauthorized={({
                                resource,
                                reason,
                                action,
                                params,
                            }) => {
                                console.log(params);
                                console.warn(
                                    `You cannot access ${resource}-${params} resource with ${action} action because ${reason}`
                                );
                            }}
                        >
                            <TabsContextProvider>
                                <ThemedLayoutV2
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
                                </ThemedLayoutV2>
                            </TabsContextProvider>
                        </CanAccess>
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
