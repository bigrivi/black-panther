import { registerFieldType } from "../registry";

import { basicFieldTypes } from "./basic";
import { cascaderFieldTypes } from "./cascader";
import { choiceFieldTypes } from "./choice";
import { dateFieldTypes } from "./date";
import { jsonFieldTypes } from "./json";
import { listTableFieldTypes } from "./list-table";
import { miscFieldTypes } from "./misc";
import { referenceFieldTypes } from "./reference";
import { richtextFieldTypes } from "./richtext";
import { timeRangeFieldTypes } from "./time-range";
import { uploadFieldTypes } from "./upload";

/** Every built-in value type, registered once at module load. */
const builtIn = {
    ...basicFieldTypes,
    ...cascaderFieldTypes,
    ...choiceFieldTypes,
    ...dateFieldTypes,
    ...jsonFieldTypes,
    ...listTableFieldTypes,
    ...miscFieldTypes,
    ...referenceFieldTypes,
    ...richtextFieldTypes,
    ...timeRangeFieldTypes,
    ...uploadFieldTypes,
};

for (const [type, def] of Object.entries(builtIn)) {
    registerFieldType(type, def);
}

export { registerFieldType } from "../registry";
export type { ColumnCtx, FieldTypeDef, FormFieldProps } from "../registry";
