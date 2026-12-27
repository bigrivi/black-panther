import { registerFieldType } from "../registry";

import { basicFieldTypes } from "./basic";
import { choiceFieldTypes } from "./choice";
import { dateFieldTypes } from "./date";
import { jsonFieldTypes } from "./json";
import { listTableFieldTypes } from "./list-table";
import { referenceFieldTypes } from "./reference";

/** Every built-in value type, registered once at module load. */
const builtIn = {
    ...basicFieldTypes,
    ...choiceFieldTypes,
    ...dateFieldTypes,
    ...jsonFieldTypes,
    ...listTableFieldTypes,
    ...referenceFieldTypes,
};

for (const [type, def] of Object.entries(builtIn)) {
    registerFieldType(type, def);
}

export { registerFieldType } from "../registry";
export type { ColumnCtx, FieldTypeDef, FormFieldProps } from "../registry";
