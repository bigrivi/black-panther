import {
    Fragment,
    useCallback,
    useContext,
    useEffect,
    useRef,
    useState,
} from "react";
import { useNavigate } from "react-router";

import { getCommands } from "@/components/extension-points";
import { ColorModeContext } from "@/contexts";
import axiosInstance from "@/libs/axios";
import {
    Box,
    Dialog,
    DialogContent,
    Divider,
    LinearProgress,
    List,
    ListItemButton,
    ListItemText,
    ListSubheader,
    TextField,
    Typography,
} from "@mui/material";
import {
    useGetIdentity,
    useGetLocale,
    useLogout,
    useMenu,
    useNavigation,
    useSetLocale,
} from "@refinedev/core";

interface SearchItem {
    module: string;
    id: number;
    title: string;
    subtitle: string[];
    link: string;
}

/** Wrap the first case-insensitive match so the palette can show why it matched. */
const highlight = (text: string, needle: string) => {
    if (!needle) return text;
    const index = text.toLowerCase().indexOf(needle.toLowerCase());
    if (index < 0) return text;
    return (
        <>
            {text.slice(0, index)}
            <Box
                component="mark"
                sx={{ bgcolor: "warning.light", color: "inherit", p: 0 }}
            >
                {text.slice(index, index + needle.length)}
            </Box>
            {text.slice(index + needle.length)}
        </>
    );
};

/** Cmd/Ctrl+K palette: registered commands plus server-side record search. */
export const CommandPalette = () => {
    const navigate = useNavigate();
    const { mode, setMode } = useContext(ColorModeContext);
    const { mutate: logout } = useLogout();
    const { menuItems } = useMenu();
    const { create: createRecord } = useNavigation();
    const { data: identity } = useGetIdentity<{ permissions?: string[] }>();
    const permissions = identity?.permissions ?? [];
    const changeLanguage = useSetLocale();
    const locale = useGetLocale();
    const currentLocale = locale();
    const [open, setOpen] = useState(false);
    const [query, setQuery] = useState("");
    const [records, setRecords] = useState<SearchItem[]>([]);
    const [loading, setLoading] = useState(false);
    const [active, setActive] = useState(0);
    const abort = useRef<AbortController | null>(null);

    useEffect(() => {
        const handler = (event: KeyboardEvent) => {
            if (
                (event.metaKey || event.ctrlKey) &&
                event.key.toLowerCase() === "k"
            ) {
                event.preventDefault();
                setOpen((value) => !value);
            }
        };
        window.addEventListener("keydown", handler);
        return () => window.removeEventListener("keydown", handler);
    }, []);

    const load = useCallback(async (value: string) => {
        abort.current?.abort();
        if (value.trim().length < 2) {
            setRecords([]);
            setLoading(false);
            return;
        }
        const controller = new AbortController();
        abort.current = controller;
        setLoading(true);
        try {
            const { data } = await axiosInstance.get("/search", {
                params: { q: value, limit: 10 },
                signal: controller.signal,
            });
            setRecords(data.items);
        } catch {
            // Aborted or unavailable: keep the previous list.
        } finally {
            if (abort.current === controller) setLoading(false);
        }
    }, []);

    useEffect(() => {
        const timer = window.setTimeout(() => void load(query), 200);
        return () => window.clearTimeout(timer);
    }, [query, load]);

    const commands = getCommands().filter(
        (command) => !command.visible || command.visible()
    );
    const flattenPages = (
        items: typeof menuItems
    ): { name: string; label: string; route?: string }[] =>
        items.flatMap((item) => [
            {
                name: item.name,
                label: item.label ?? item.name,
                route: item.route,
            },
            ...flattenPages(item.children ?? []),
        ]);
    const pages = flattenPages(menuItems).filter(
        (page) =>
            page.route &&
            (!query || page.label.toLowerCase().includes(query.toLowerCase()))
    );
    const builtins = [
        {
            id: "theme",
            title:
                mode === "light"
                    ? "Switch to dark mode"
                    : "Switch to light mode",
            run: () => setMode(),
        },
        {
            id: "language",
            title:
                currentLocale === "zh" ? "Switch to English" : "切换到简体中文",
            run: () => changeLanguage(currentLocale === "zh" ? "en" : "zh"),
        },
        { id: "logout", title: "Sign out", run: () => logout() },
        ...pages
            .filter(
                (page) =>
                    page.route && permissions.includes(`${page.name}:create`)
            )
            .map((page) => ({
                id: `new-${page.name}`,
                title: `New ${page.label}`,
                run: () => createRecord(page.name),
            })),
    ].filter(
        (item) =>
            !query || item.title.toLowerCase().includes(query.toLowerCase())
    );
    const matchingCommands = commands.filter(
        (command) =>
            !query ||
            command.title.toLowerCase().includes(query.toLowerCase()) ||
            (command.keywords ?? []).some((word) =>
                word.toLowerCase().includes(query.toLowerCase())
            )
    );
    const options = [
        ...pages.map((page) => ({
            key: `p-${page.name}`,
            section: "Pages",
            title: page.label,
            subtitle: page.route ?? "",
            run: () => navigate(page.route ?? "/"),
        })),
        ...records.map((item) => ({
            key: `r-${item.module}-${item.id}`,
            section: "Records",
            title: item.title,
            subtitle: [item.module, ...item.subtitle]
                .filter(Boolean)
                .join(" · "),
            run: () => navigate(item.link),
        })),
        ...matchingCommands.map((command) => ({
            key: `c-${command.id}`,
            section: "Actions",
            title: command.title,
            subtitle: "",
            run: command.perform,
        })),
        ...builtins.map((item) => ({
            key: `b-${item.id}`,
            section: "Actions",
            title: item.title,
            subtitle: "",
            run: item.run,
        })),
    ];

    const choose = (option?: (typeof options)[number]) => {
        if (!option) return;
        option.run();
        setOpen(false);
        setQuery("");
        setActive(0);
    };

    return (
        <Dialog
            open={open}
            onClose={() => setOpen(false)}
            fullWidth
            maxWidth="sm"
            aria-label="Command palette"
        >
            <DialogContent sx={{ p: 0 }}>
                <TextField
                    autoFocus
                    fullWidth
                    placeholder="Search or run a command"
                    value={query}
                    onChange={(event) => {
                        setQuery(event.target.value);
                        setActive(0);
                    }}
                    onKeyDown={(event) => {
                        if (event.key === "ArrowDown") {
                            event.preventDefault();
                            setActive((index) =>
                                options.length
                                    ? Math.min(index + 1, options.length - 1)
                                    : 0
                            );
                        } else if (event.key === "ArrowUp") {
                            event.preventDefault();
                            setActive((index) => Math.max(index - 1, 0));
                        } else if (event.key === "Enter") {
                            event.preventDefault();
                            choose(options[active]);
                        } else if (event.key === "Escape") {
                            setOpen(false);
                        }
                    }}
                    slotProps={{
                        input: { sx: { p: 2 } },
                        htmlInput: {
                            role: "combobox",
                            "aria-expanded": true,
                            "aria-controls": "command-options",
                            "aria-activedescendant":
                                options.length > 0
                                    ? `command-option-${active}`
                                    : undefined,
                        },
                    }}
                />
                <Divider />
                {loading && <LinearProgress />}
                <List
                    dense
                    id="command-options"
                    role="listbox"
                    aria-label="Matches"
                >
                    {options.length === 0 && (
                        <Typography
                            variant="body2"
                            color="text.secondary"
                            sx={{ p: 2 }}
                        >
                            Nothing matches
                        </Typography>
                    )}
                    {options.map((option, index) => (
                        <Fragment key={option.key}>
                            {(index === 0 ||
                                options[index - 1].section !==
                                    option.section) && (
                                <ListSubheader disableSticky>
                                    {option.section}
                                </ListSubheader>
                            )}
                            <ListItemButton
                                id={`command-option-${index}`}
                                role="option"
                                aria-label={option.title}
                                aria-selected={index === active}
                                selected={index === active}
                                onClick={() => choose(option)}
                            >
                                <ListItemText
                                    primary={highlight(option.title, query)}
                                    secondary={option.subtitle}
                                />
                            </ListItemButton>
                        </Fragment>
                    ))}
                </List>
            </DialogContent>
        </Dialog>
    );
};
