import { mergeResources, ModuleEntry } from "@/modules/merge";
import { appModules } from "@/modules/registry";
import { Dashboard, Settings } from "@mui/icons-material";
import { ResourceProps } from "@refinedev/core";

/** Modules whose pages are handwritten in this app; the backend skips them. */
const SYSTEM_RESOURCES = (t): ResourceProps[] => [
    {
        name: "system_manager",
        meta: {
            label: t("menus.system"),
            icon: <Settings />,
        },
    },
    {
        name: "user",
        list: "/users",
        create: "/users/create",
        edit: "/users/edit/:id",
        show: "/users/show/:id",
        meta: {
            canDelete: true,
            label: t("menus.system.user"),
            parent: "system_manager",
        },
    },
    {
        name: "role",
        list: "/roles",
        create: "/roles/create",
        edit: "/roles/edit/:id",
        show: "/roles/show/:id",
        meta: {
            canDelete: true,
            label: t("menus.system.role"),
            parent: "system_manager",
        },
    },
    {
        name: "position",
        list: "/positions",
        create: "/positions/create",
        edit: "/positions/edit/:id",
        show: "/positions/show/:id",
        meta: {
            canDelete: true,
            label: t("menus.system.position"),
            parent: "system_manager",
        },
    },
    {
        name: "department",
        list: "/departments",
        create: "/departments/create",
        edit: "/departments/edit/:id",
        show: "/departments/show/:id",
        meta: {
            canDelete: true,
            label: t("menus.system.department"),
            parent: "system_manager",
        },
    },
    {
        name: "resource",
        list: "/resources",
        create: "/resources/create",
        edit: "/resources/edit/:id",
        show: "/resources/show/:id",
        meta: {
            canDelete: true,
            label: t("menus.system.resource"),
            parent: "system_manager",
        },
    },
    {
        name: "policy",
        list: "/policy",
        meta: {
            label: t("menus.system.policy"),
            parent: "system_manager",
        },
    },
    {
        name: "enum",
        list: "/enums",
        create: "/enums/create",
        edit: "/enums/edit/:id",
        meta: {
            label: t("menus.system.enum"),
            parent: "system_manager",
        },
    },
    {
        name: "parameter",
        list: "/parameters",
        create: "/parameters/create",
        edit: "/parameters/edit/:id",
        meta: {
            label: t("menus.system.parameterSetting"),
            parent: "system_manager",
        },
    },
    {
        name: "login_log",
        list: "/login-logs",
        meta: {
            label: t("menus.system.loginLog"),
            parent: "system_manager",
        },
    },
    {
        name: "operation_log",
        list: "/operation-logs",
        meta: {
            label: t("menus.system.operationLog"),
            parent: "system_manager",
        },
    },
    {
        name: "audit_log",
        list: "/audit-logs",
        meta: {
            label: t("menus.system.auditLog"),
            parent: "system_manager",
        },
    },
    {
        name: "online_user",
        list: "/online-users",
        meta: {
            label: t("menus.system.onlineUser"),
            parent: "system_manager",
        },
    },
    {
        name: "attachment_file",
        list: "/attachments",
        meta: {
            label: t("menus.system.attachment"),
            parent: "system_manager",
        },
    },
    {
        name: "job",
        list: "/jobs",
        meta: {
            label: t("menus.system.job"),
            parent: "system_manager",
        },
    },
    {
        name: "announcement",
        list: "/announcements",
        meta: {
            label: t("menus.system.announcement"),
            parent: "system_manager",
        },
    },
    {
        name: "monitor",
        list: "/monitor",
        meta: {
            label: t("menus.system.monitor"),
            parent: "system_manager",
        },
    },
    {
        // Reached from the header menu; it needs a resource entry so the route
        // resolves, but it is not a sidebar item.
        name: "profile",
        list: "/profile",
        meta: {
            label: t("profile.title"),
            hide: true,
        },
    },
];

export type { ModuleEntry } from "@/modules/merge";

/**
 * Static pages plus the backend modules the current user may list.
 *
 * Returns a new array only when its inputs change, so Refine does not reset
 * routing state on every render.
 */
export const resources = (t, modules: ModuleEntry[] = []): ResourceProps[] => {
    // A frontend module may replace its generated business entry (custom label,
    // page paths) or add a resource the backend index does not know about.
    const declared = appModules.flatMap((module) =>
        typeof module.resources === "function"
            ? module.resources(t)
            : module.resources ?? []
    );
    const base: ResourceProps[] = [
        {
            name: "dashboard",
            list: "/",
            meta: {
                label: t("menus.dashboard"),
                icon: <Dashboard />,
            },
        },
        ...SYSTEM_RESOURCES(t),
    ];
    return mergeResources(t, base, modules, declared);
};
