import { createElement } from "react";

import type { Translate } from "@/components/schema-form/registry";
import Campaign from "@mui/icons-material/Campaign";
import Event from "@mui/icons-material/Event";
import Extension from "@mui/icons-material/Extension";
import GridView from "@mui/icons-material/GridView";
import Rule from "@mui/icons-material/Rule";
import Subject from "@mui/icons-material/Subject";
import TaskAlt from "@mui/icons-material/TaskAlt";
import Toys from "@mui/icons-material/Toys";
import Widgets from "@mui/icons-material/Widgets";
import type { ResourceProps } from "@refinedev/core";

/** One backend CRUD module returned by `GET /api/schema`. */
export interface ModuleEntry {
    module: string;
    name: string;
}

/** Sidebar icons per business module; unlisted modules get a generic one. */
const MODULE_ICONS: Record<string, typeof Widgets> = {
    announcement: Campaign,
    custom_field: Extension,
    event: Event,
    notification_rule: Rule,
    notification_template: Subject,
    task: TaskAlt,
    toy: Toys,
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
            icon: createElement(MODULE_ICONS[module] ?? Widgets),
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
                icon: createElement(GridView),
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
