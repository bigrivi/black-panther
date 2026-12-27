import { IEnum, IEnumOption } from "@/interfaces";
import { Chip } from "@mui/material";
import { useList } from "@refinedev/core";

const CHIP_COLORS = new Set([
    "default",
    "primary",
    "secondary",
    "error",
    "info",
    "success",
    "warning",
]);

/** Find a dictionary item by stored value or by item id (both are used). */
export function findDictItem(
    items: IEnumOption[] | undefined,
    value: string | number | null | undefined
): IEnumOption | undefined {
    if (!items || value === null || value === undefined || value === "") {
        return undefined;
    }
    return items.find(
        (item) =>
            String(item.value) === String(value) ||
            String(item.id) === String(value)
    );
}

export type DictLabelProps = {
    enumKey: string;
    value: string | number | null | undefined;
    fallback?: string;
};

/** Render a dictionary value as a (possibly colored) tag, RuoYi-style. */
export const DictLabel = ({ enumKey, value, fallback }: DictLabelProps) => {
    const { result: data } = useList<IEnum>({
        resource: "enum",
        filters: [{ field: "key", operator: "eq", value: enumKey }],
        pagination: { mode: "off" },
    });
    const matched = data?.data?.find((entry) => entry.key === enumKey);
    const item = findDictItem(matched?.items, value);
    if (!item) {
        return <>{fallback ?? value ?? "-"}</>;
    }
    const color =
        item.tag && CHIP_COLORS.has(item.tag)
            ? (item.tag as "success")
            : "default";
    return (
        <Chip
            size="small"
            label={item.name}
            color={color}
            variant={item.tag ? "filled" : "outlined"}
        />
    );
};
