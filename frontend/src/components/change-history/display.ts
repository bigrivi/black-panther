/** The subset of the translate function this component needs. */
type Translate = (key: string, options?: Record<string, unknown>) => string;

/** i18n namespace of the modules whose pages are handwritten. */
const FIELD_NAMESPACES: Record<string, string> = {
    user: "users",
    role: "roles",
    department: "departments",
    position: "positions",
    resource: "resources",
    enum: "enums",
    parameter: "parameterSettings",
};

const camelCase = (value: string) =>
    value.replace(/_([a-z])/g, (_, letter: string) => letter.toUpperCase());

/** Translate a column name using the namespace of the module it belongs to. */
export const fieldLabel = (t: Translate, entity: string, field: string) => {
    const namespace = FIELD_NAMESPACES[entity] ?? entity;
    return t(`${namespace}.fields.${camelCase(field)}`, {
        defaultValue: `${entity}.${field}`,
    });
};

/** Render a stored audit value; an empty old/new means the field was unset. */
export const formatAuditValue = (value: unknown) => {
    if (value === null || value === undefined || value === "") {
        return "—";
    }
    return typeof value === "object" ? JSON.stringify(value) : String(value);
};
