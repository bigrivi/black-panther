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

export interface ModuleEntry {
    module: string;
    name: string;
}

/** One backend CRUD module, rendered by the generic `/:resource` pages. */
const businessResource = ({ module, name }: ModuleEntry, t): ResourceProps => {
    const labelKey = `${module}.title`;
    const label = t(labelKey);
    return {
        name: module,
        list: `/${module}`,
        create: `/${module}/create`,
        edit: `/${module}/edit/:id`,
        meta: {
            canDelete: true,
            // Fall back to the resource name from the backend when untranslated.
            label: label === labelKey ? name : label,
            parent: "business_modules",
        },
    };
};

/**
 * Static pages plus the backend modules the current user may list.
 *
 * Returns a new array only when its inputs change, so Refine does not reset
 * routing state on every render.
 */
export const resources = (t, modules: ModuleEntry[] = []): ResourceProps[] => {
    const list: ResourceProps[] = [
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
    if (modules.length > 0) {
        list.push({
            name: "business_modules",
            meta: {
                label: t("menus.business"),
            },
        });
        list.push(...modules.map((module) => businessResource(module, t)));
    }
    return list;
};
