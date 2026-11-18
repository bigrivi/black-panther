import valueTypes from "../../../shared/value-types.json";

export const VALUE_TYPES = valueTypes;

export type SchemaValueType = (typeof valueTypes)[number];
