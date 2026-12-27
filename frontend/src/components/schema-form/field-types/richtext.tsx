import { useRef } from "react";
import { useController, useFormContext } from "react-hook-form";

import Code from "@mui/icons-material/Code";
import FormatBold from "@mui/icons-material/FormatBold";
import FormatItalic from "@mui/icons-material/FormatItalic";
import FormatListBulleted from "@mui/icons-material/FormatListBulleted";
import Link from "@mui/icons-material/Link";
import Title from "@mui/icons-material/Title";
import { IconButton, Stack, TextField } from "@mui/material";

import { FieldTypeDef, FormFieldProps, helperTextOf } from "../registry";

/**
 * Markdown-flavoured rich text: a toolbar wraps/inserts syntax around the
 * selection. The stored value stays plain markdown text (no HTML), matching
 * the platform's plain-text storage rule for dynamic fields.
 */
const RichTextForm = ({
    field,
    name,
    required,
    renderHelp,
}: FormFieldProps) => {
    const { control } = useFormContext();
    const { field: controllerField } = useController({ name, control });
    const inputRef = useRef<HTMLInputElement | HTMLTextAreaElement>(null);

    const apply = (wrap: (selected: string) => string) => {
        const el = inputRef.current;
        const current = String(controllerField.value ?? "");
        if (!el) {
            controllerField.onChange(wrap(current));
            return;
        }
        const start = el.selectionStart ?? current.length;
        const end = el.selectionEnd ?? current.length;
        const selected = current.slice(start, end) || "text";
        const replacement = wrap(selected);
        const next =
            current.slice(0, start) + replacement + current.slice(end);
        controllerField.onChange(next);
        requestAnimationFrame(() => {
            el.focus();
            el.setSelectionRange(start, start + replacement.length);
        });
    };

    const prefixLines = (prefix: string) => (selected: string) =>
        selected
            .split("\n")
            .map((line) => `${prefix}${line}`)
            .join("\n");

    const tools = [
        {
            label: "Bold",
            Icon: FormatBold,
            wrap: (s: string) => `**${s}**`,
        },
        {
            label: "Italic",
            Icon: FormatItalic,
            wrap: (s: string) => `*${s}*`,
        },
        {
            label: "Code",
            Icon: Code,
            wrap: (s: string) => `\`${s}\``,
        },
        {
            label: "Link",
            Icon: Link,
            wrap: (s: string) => `[${s}](url)`,
        },
        {
            label: "List",
            Icon: FormatListBulleted,
            wrap: prefixLines("- "),
        },
        {
            label: "Heading",
            Icon: Title,
            wrap: prefixLines("## "),
        },
    ];

    return (
        <Stack spacing={0.5}>
            <Stack direction="row" spacing={0.5}>
                {tools.map(({ label, Icon, wrap }) => (
                    <IconButton
                        key={label}
                        size="small"
                        title={label}
                        aria-label={label}
                        onMouseDown={(event) => event.preventDefault()}
                        onClick={() => apply(wrap)}
                    >
                        <Icon fontSize="small" />
                    </IconButton>
                ))}
            </Stack>
            <TextField
                id={name}
                name={name}
                fullWidth
                multiline
                minRows={4}
                maxRows={10}
                required={required}
                value={String(controllerField.value ?? "")}
                onChange={(event) =>
                    controllerField.onChange(event.target.value)
                }
                onBlur={controllerField.onBlur}
                inputRef={inputRef}
                helperText={helperTextOf(field, renderHelp)}
            />
        </Stack>
    );
};

const richtext: FieldTypeDef = {
    Form: RichTextForm,
    defaultValue: () => "",
};

export const richtextFieldTypes: Record<string, FieldTypeDef> = {
    richtext,
};
