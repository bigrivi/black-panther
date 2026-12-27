import type { ReactNode } from "react";

import type { ModuleOverride } from "@/components/crud/overrides";
import type { ModuleExtensions } from "@/components/extension-points";
import type {
    FieldTypeDef,
    Translate,
} from "@/components/schema-form/registry";
import type { ResourceProps } from "@refinedev/core";

/** A route a module adds to the authenticated layout. */
export interface ModuleRoute {
    path: string;
    element: ReactNode;
}

/** Translation tree a module contributes to one language. */
export type ModuleLocales = Partial<
    Record<"en" | "zh", Record<string, unknown>>
>;

/**
 * Shape of the default export of `src/modules/<name>/index.ts`.
 *
 * Every field is optional, so a module only ships the half it needs.
 */
export interface AppModule {
    /** Refine resources: a business module may replace its generated entry. */
    resources?: ResourceProps[] | ((t: Translate) => ResourceProps[]);
    routes?: ModuleRoute[];
    locales?: ModuleLocales;
    /** Renderers for value types the module introduces (P2-3). */
    fieldTypes?: Record<string, FieldTypeDef>;
    /** Per-field, per-column or whole-page overrides (P2-5). */
    overrides?: ModuleOverride;
    /** Toolbar buttons, bulk actions, record panels and dashboard widgets. */
    extensions?: ModuleExtensions;
}

export interface RegisteredModule extends AppModule {
    name: string;
}

// The only file-system read Vite exposes, so a new module directory is picked
// up without editing this file. Modules are eager: registration is synchronous.
const files = import.meta.glob<{ default?: AppModule }>(
    ["./*/index.ts", "./*/index.tsx"],
    { eager: true }
);

export const appModules: RegisteredModule[] = Object.entries(files)
    .sort(([left], [right]) => left.localeCompare(right))
    .map(([path, file]) => ({
        name: path.split("/")[1],
        ...(file.default ?? {}),
    }));
