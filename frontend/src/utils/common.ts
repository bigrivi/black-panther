export function propertyExists<X, Y extends PropertyKey>(
    obj: X,
    prop: Y
): obj is X & Record<Y, unknown> {
    return (
        typeof obj === "object" &&
        obj !== null &&
        Object.prototype.hasOwnProperty.call(obj, prop)
    );
}

const SIZE_UNITS = ["B", "KB", "MB", "GB"];

/** Human readable byte count, e.g. 1536 -> "1.5 KB". */
export function formatFileSize(bytes?: number | null): string {
    if (bytes == null) {
        return "-";
    }
    let value = bytes;
    let unit = 0;
    while (value >= 1024 && unit < SIZE_UNITS.length - 1) {
        value /= 1024;
        unit += 1;
    }
    return `${value.toFixed(unit === 0 ? 0 : 1)} ${SIZE_UNITS[unit]}`;
}
