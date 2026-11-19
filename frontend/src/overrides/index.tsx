import { TextFieldElement } from "react-hook-form-mui";

import { registerModuleOverride } from "@/components/crud/overrides";

/**
 * Example module override for the `toy` demo module.
 *
 * Delete this block to fall back to the registered renderers. See
 * "Customising a dynamic module" in README.md.
 */
registerModuleOverride("toy", {
    fields: {
        text1: {
            Form: ({ name, required }) => (
                <TextFieldElement
                    name={name}
                    required={required}
                    fullWidth
                    InputProps={{ sx: { fontFamily: "monospace" } }}
                />
            ),
        },
    },
    columns: {
        text2: (base) => ({
            ...base,
            Cell: ({ cell }) => (
                <strong>{String(cell.getValue() ?? "")}</strong>
            ),
        }),
    },
});
