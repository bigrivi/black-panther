import { menuIcon } from "@/components/menu-icons";
import type { Translate } from "@/components/schema-form/registry";
import type { ResourceProps } from "@refinedev/core";

/** One backend CRUD module returned by `GET /api/schema`. */
export interface ModuleEntry {
    module: string;
    name: string;
}

/** One node of `GET /api/menu/tree` (database-driven sidebar menu). */
export interface MenuTreeNode {
    id: number;
    name: string;
    label_key: string;
    icon: string | null;
    path: string | null;
    sort: number;
    resource_key: string | null;
    children: MenuTreeNode[];
}

/** Sidebar icon names per business module; unlisted modules get a generic one. */
const MODULE_ICONS: Record<string, string> = {
    announcement: "Campaign",
    custom_field: "Extension",
    event: "Event",
    notification_rule: "Rule",
    notification_template: "Subject",
    task: "TaskAlt",
    toy: "Toys",
};

/** One backend CRUD module, rendered by the generic `/:resource` pages. */
const businessResource = (
    { module, name }: ModuleEntry,
    t: Translate
): ResourceProps => {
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
            icon: menuIcon(MODULE_ICONS[module]),
            parent: "business_modules",
        },
    };
};

/**
 * Combine the static pages, the backend business modules and the frontend
 * modules' own resources.
 *
 * A module resource whose `name` matches a business module replaces the
 * generated entry; any other one is appended. A resource the base already
 * declares (e.g. a system page) is ignored, so a module cannot duplicate it.
 */
export function mergeResources(
    t: Translate,
    base: ResourceProps[],
    business: ModuleEntry[] = [],
    declared: ResourceProps[] = []
): ResourceProps[] {
    const known = new Set([
        ...base.map((resource) => resource.name),
        ...business.map((module) => module.module),
    ]);
    const byName = new Map(
        declared.map((resource) => [resource.name, resource])
    );

    const list = [...base, ...declared.filter((r) => !known.has(r.name))];
    if (business.length > 0) {
        list.push({
            name: "business_modules",
            meta: {
                label: t("menus.business"),
                icon: menuIcon("GridView"),
            },
        });
        list.push(
            ...business.map(
                (module) =>
                    byName.get(module.module) ?? businessResource(module, t)
            )
        );
    }
    return list;
}
