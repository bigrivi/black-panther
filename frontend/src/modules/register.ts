import { registerModuleOverride } from "@/components/crud/overrides";
import {
    registerBulkAction,
    registerListToolbarAction,
    registerRecordPanel,
    registerWidgetType,
} from "@/components/extension-points";
import { registerFieldType } from "@/components/schema-form/registry";
import i18n from "@/i18n";

import { appModules } from "./registry";

/**
 * Apply each module's i18n, field types and page overrides.
 *
 * Runs as an import side effect from `src/index.tsx`, after `i18n` is created
 * and before the first render.
 */
for (const module of appModules) {
    for (const [language, bundle] of Object.entries(module.locales ?? {})) {
        i18n.addResourceBundle(language, "translation", bundle, true, true);
    }
    for (const [type, definition] of Object.entries(module.fieldTypes ?? {})) {
        registerFieldType(type, definition);
    }
    if (module.overrides) {
        registerModuleOverride(module.name, module.overrides);
    }
    for (const action of module.extensions?.toolbar ?? []) {
        registerListToolbarAction(action);
    }
    for (const action of module.extensions?.bulk ?? []) {
        registerBulkAction(action);
    }
    for (const panel of module.extensions?.panels ?? []) {
        registerRecordPanel(panel);
    }
    for (const [type, definition] of Object.entries(
        module.extensions?.widgets ?? {}
    )) {
        registerWidgetType(type, definition);
    }
}
