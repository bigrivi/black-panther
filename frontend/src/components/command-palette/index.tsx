import { useCallback, useContext, useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router";

import { getCommands } from "@/components/extension-points";
import { ColorModeContext } from "@/contexts";
import axiosInstance from "@/libs/axios";
import {
    Dialog,
    DialogContent,
    Divider,
    List,
    ListItemButton,
    ListItemText,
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
    const [active, setActive] = useState(0);
    const abort = useRef<AbortController | null>(null);

    useEffect(() => {
        const handler = (event: KeyboardEvent) => {
            if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "k") {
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
            return;
        }
        const controller = new AbortController();
        abort.current = controller;
        try {
            const { data } = await axiosInstance.get("/search", {
                params: { q: value, limit: 10 },
                signal: controller.signal,
            });
            setRecords(data.data.items);
        } catch {
            // Aborted or unavailable: keep the previous list.
        }
    }, []);

    useEffect(() => {
        const timer = window.setTimeout(() => void load(query), 200);
        return () => window.clearTimeout(timer);
    }, [query, load]);

    const commands = getCommands().filter((command) => !command.visible || command.visible());
    const flattenPages = (items: typeof menuItems): { name: string; label: string; route?: string }[] =>
        items.flatMap((item) => [
            { name: item.name, label: item.label ?? item.name, route: item.route },
            ...flattenPages(item.children ?? []),
        ]);
    const pages = flattenPages(menuItems).filter(
        (page) => page.route && (!query || page.label.toLowerCase().includes(query.toLowerCase()))
    );
    const builtins = [
        {
            id: "theme",
            title: mode === "light" ? "Switch to dark mode" : "Switch to light mode",
            run: () => setMode(),
        },
        {
            id: "language",
            title: currentLocale === "zh" ? "Switch to English" : "切换到简体中文",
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
    ].filter((item) => !query || item.title.toLowerCase().includes(query.toLowerCase()));
    const matchingCommands = commands.filter(
        (command) =>
            !query ||
            command.title.toLowerCase().includes(query.toLowerCase()) ||
            (command.keywords ?? []).some((word) => word.toLowerCase().includes(query.toLowerCase()))
    );
    const options = [
        ...pages.map((page) => ({
            key: `p-${page.name}`,
            title: page.label,
            subtitle: page.route ?? "",
            run: () => navigate(page.route ?? "/"),
        })),
        ...records.map((item) => ({
            key: `r-${item.module}-${item.id}`,
            title: item.title,
            subtitle: [item.module, ...item.subtitle].filter(Boolean).join(" · "),
            run: () => navigate(item.link),
        })),
        ...matchingCommands.map((command) => ({
            key: `c-${command.id}`,
            title: command.title,
            subtitle: "",
            run: command.perform,
        })),
        ...builtins.map((item) => ({
            key: `b-${item.id}`,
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
        <Dialog open={open} onClose={() => setOpen(false)} fullWidth maxWidth="sm">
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
                            setActive((index) => Math.min(index + 1, options.length - 1));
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
                    slotProps={{ input: { sx: { p: 2 } } }}
                />
                <Divider />
                <List dense>
                    {options.length === 0 && (
                        <Typography variant="body2" color="text.secondary" sx={{ p: 2 }}>
                            Nothing matches
                        </Typography>
                    )}
                    {options.map((option, index) => (
                        <ListItemButton key={option.key} selected={index === active} onClick={() => choose(option)}>
                            <ListItemText primary={option.title} secondary={option.subtitle} />
                        </ListItemButton>
                    ))}
                </List>
            </DialogContent>
        </Dialog>
    );
};
