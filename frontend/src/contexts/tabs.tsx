import React, {
    createContext,
    type PropsWithChildren,
    useCallback,
    useContext,
    useEffect,
    useMemo,
    useState,
} from "react";
import { useLocation, useNavigate } from "react-router";

/** Upper bound on open tabs; the oldest inactive tab is dropped first. */
export const MAX_TABS = 10;

const TABS_KEY = "openTabs";
const ENABLED_KEY = "tabsEnabled";

export type OpenTab = {
    /** Page identity: the first path segment, so edit/create share a tab. */
    path: string;
    /** Last visited URL of that page, filters and pagination included. */
    href: string;
};

type TabsContextType = {
    enabled: boolean;
    setEnabled: (value: boolean) => void;
    tabs: OpenTab[];
    activePath: string;
    close: (path: string) => void;
    closeOthers: () => void;
    closeOthersFor: (path: string) => void;
    closeAll: () => void;
    closeSide: (path: string, side: "left" | "right") => void;
    refresh: () => void;
    refreshTab: (path: string) => void;
    select: (tab: OpenTab) => void;
};

const TabsContext = createContext<TabsContextType>({} as TabsContextType);

/** Collapse a route to the page it belongs to: /users/edit/3 -> /users. */
export function pagePath(pathname: string): string {
    const [first] = pathname.split("/").filter(Boolean);
    return first ? `/${first}` : "/";
}

/** Add or update a tab, dropping the oldest inactive one past the limit. */
export function addTab(
    tabs: OpenTab[],
    path: string,
    href: string,
    max = MAX_TABS
): OpenTab[] {
    const known = tabs.some((tab) => tab.path === path);
    const next = known
        ? tabs.map((tab) => (tab.path === path ? { ...tab, href } : tab))
        : [...tabs, { path, href }];
    if (next.length <= max) return next;
    const index = next.findIndex((tab) => tab.path !== path);
    return next.filter((_, position) => position !== index);
}

/** Where to go after closing a tab: its right neighbour, else its left one. */
export function neighborHref(tabs: OpenTab[], closing: string): string {
    const index = tabs.findIndex((tab) => tab.path === closing);
    const remaining = tabs.filter((tab) => tab.path !== closing);
    const neighbor = remaining[Math.min(index, remaining.length - 1)];
    return neighbor?.href ?? "/";
}

/** Tabs kept when closing everything on one side of ``path`` (path kept). */
export function keepSide(
    tabs: OpenTab[],
    path: string,
    side: "left" | "right"
): OpenTab[] {
    const index = tabs.findIndex((tab) => tab.path === path);
    if (index < 0) {
        return tabs;
    }
    return tabs.filter((_, position) =>
        side === "left" ? position >= index : position <= index
    );
}

function readTabs(): OpenTab[] {
    try {
        const stored = JSON.parse(sessionStorage.getItem(TABS_KEY) ?? "[]");
        if (!Array.isArray(stored)) return [];
        return stored.filter(
            (tab): tab is OpenTab =>
                typeof tab?.path === "string" && typeof tab?.href === "string"
        );
    } catch {
        // A corrupt entry must not break the layout.
        return [];
    }
}

function readEnabled(): boolean {
    return localStorage.getItem(ENABLED_KEY) !== "false";
}

export const TabsContextProvider: React.FC<PropsWithChildren> = ({
    children,
}) => {
    const location = useLocation();
    const navigate = useNavigate();
    const [tabs, setTabs] = useState<OpenTab[]>(readTabs);
    const [enabled, setEnabledState] = useState(readEnabled);
    const activePath = pagePath(location.pathname);

    useEffect(() => {
        sessionStorage.setItem(TABS_KEY, JSON.stringify(tabs));
    }, [tabs]);

    useEffect(() => {
        if (!enabled) return;
        const href = location.pathname + location.search;
        setTabs((previous) => addTab(previous, activePath, href));
    }, [activePath, enabled, location.pathname, location.search]);

    const setEnabled = useCallback((value: boolean) => {
        localStorage.setItem(ENABLED_KEY, String(value));
        setEnabledState(value);
    }, []);

    const close = useCallback(
        (path: string) => {
            if (!tabs.some((tab) => tab.path === path)) return;
            const target = neighborHref(tabs, path);
            setTabs(tabs.filter((tab) => tab.path !== path));
            if (path === activePath) navigate(target);
        },
        [activePath, navigate, tabs]
    );

    const closeOthers = useCallback(() => {
        setTabs((previous) =>
            previous.filter((tab) => tab.path === activePath)
        );
    }, [activePath]);

    const closeOthersFor = useCallback(
        (path: string) => {
            const target = tabs.find((tab) => tab.path === path);
            if (!target) {
                return;
            }
            setTabs([target]);
            if (path !== activePath) {
                navigate(target.href);
            }
        },
        [activePath, navigate, tabs]
    );

    const closeAll = useCallback(() => {
        setTabs([]);
        if (activePath !== "/") {
            navigate("/");
        }
    }, [activePath, navigate]);

    const closeSide = useCallback(
        (path: string, side: "left" | "right") => {
            const kept = keepSide(tabs, path, side);
            if (kept.length === tabs.length) {
                return;
            }
            setTabs(kept);
            if (!kept.some((tab) => tab.path === activePath)) {
                const target = kept.find((tab) => tab.path === path);
                navigate(target?.href ?? "/");
            }
        },
        [activePath, navigate, tabs]
    );

    // React has no keep-alive; a full reload is the honest "refresh".
    const refresh = useCallback(() => {
        navigate(0);
    }, [navigate]);

    const refreshTab = useCallback(
        (path: string) => {
            if (path === activePath) {
                navigate(0);
                return;
            }
            const target = tabs.find((tab) => tab.path === path);
            if (target) {
                window.location.assign(target.href);
            }
        },
        [activePath, navigate, tabs]
    );

    const select = useCallback(
        (tab: OpenTab) => {
            navigate(tab.href);
        },
        [navigate]
    );

    const value = useMemo(
        () => ({
            enabled,
            setEnabled,
            tabs,
            activePath,
            close,
            closeOthers,
            closeOthersFor,
            closeAll,
            closeSide,
            refresh,
            refreshTab,
            select,
        }),
        [
            enabled,
            setEnabled,
            tabs,
            activePath,
            close,
            closeOthers,
            closeOthersFor,
            closeAll,
            closeSide,
            refresh,
            refreshTab,
            select,
        ]
    );

    return (
        <TabsContext.Provider value={value}>{children}</TabsContext.Provider>
    );
};

export const useTabsContext = () => useContext(TabsContext);
