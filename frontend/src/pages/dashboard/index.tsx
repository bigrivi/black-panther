import { useCallback, useEffect, useState } from "react";

import { getWidgetType, type WidgetData } from "@/components/extension-points";
import { IUser, UiField } from "@/interfaces";
import axiosInstance from "@/libs/axios";
import {
    Box,
    Button,
    Card,
    CardContent,
    Dialog,
    DialogActions,
    DialogContent,
    DialogTitle,
    MenuItem,
    Select,
    Stack,
    TextField,
    Typography,
} from "@mui/material";
import { useGetIdentity, useTranslate } from "@refinedev/core";

interface WidgetConfig {
    id: string;
    type: string;
    title: string;
    size: "S" | "M" | "L";
    config: {
        module: string;
        filter?: { field: string; op: string; value: string | null }[];
        aggregate?: { fn: string; field?: string | null };
        group_by?: { field: string; bucket?: string | null } | null;
        fields?: string[];
        limit?: number;
    };
}

interface FilterDraft {
    field: string;
    op: string;
    value: string;
}

const FILTER_OPS = [
    "eq",
    "ne",
    "gt",
    "gte",
    "lt",
    "lte",
    "in",
    "between",
    "cont",
    "isnull",
    "notnull",
];
const NO_VALUE_OPS = new Set(["isnull", "notnull"]);

const STORAGE_KEY = "dashboard.widgets";
const SIZE_COLUMNS: Record<WidgetConfig["size"], number> = {
    S: 3,
    M: 6,
    L: 12,
};

const DEFAULT_WIDGETS: WidgetConfig[] = [
    {
        id: "welcome-count",
        type: "metric",
        title: "Roles",
        size: "S",
        config: { module: "role", aggregate: { fn: "count" } },
    },
    {
        id: "roles-by-scope",
        type: "pie",
        title: "Roles by data scope",
        size: "M",
        config: {
            module: "role",
            aggregate: { fn: "count" },
            group_by: { field: "data_scope" },
        },
    },
];

const loadWidgets = (): WidgetConfig[] => {
    try {
        const raw = localStorage.getItem(STORAGE_KEY);
        return raw ? (JSON.parse(raw) as WidgetConfig[]) : DEFAULT_WIDGETS;
    } catch {
        return DEFAULT_WIDGETS;
    }
};

const WidgetCard = ({
    widget,
    tick,
}: {
    widget: WidgetConfig;
    tick: number;
}) => {
    const [data, setData] = useState<WidgetData | undefined>();
    const [error, setError] = useState(false);
    const Registered = getWidgetType(widget.type)?.Component;

    useEffect(() => {
        let cancelled = false;
        const load = async () => {
            try {
                const response = await axiosInstance.post(
                    "/dashboard/widget_data",
                    { config: widget.config }
                );
                if (!cancelled) {
                    setData(response.data.data);
                    setError(false);
                }
            } catch {
                if (!cancelled) setError(true);
            }
        };
        void load();
        return () => {
            cancelled = true;
        };
    }, [widget.config, tick]);

    return (
        <Card variant="outlined" sx={{ height: "100%" }}>
            <CardContent>
                <Typography variant="subtitle2" gutterBottom>
                    {widget.title}
                </Typography>
                {error && (
                    <Typography color="error" variant="body2">
                        Failed to load
                    </Typography>
                )}
                {!error && data?.status === "forbidden" && (
                    <Typography color="text.secondary" variant="body2">
                        No permission
                    </Typography>
                )}
                {!error && data?.status !== "forbidden" && Registered && (
                    <Registered
                        config={
                            widget.config as unknown as Record<string, unknown>
                        }
                        data={data}
                    />
                )}
                {data?.truncated && (
                    <Typography variant="caption" color="text.secondary">
                        Truncated
                    </Typography>
                )}
            </CardContent>
        </Card>
    );
};

export const DashboardPage = () => {
    const { data: user } = useGetIdentity<IUser | null>();
    const translate = useTranslate();
    const [widgets, setWidgets] = useState<WidgetConfig[]>(loadWidgets);
    const [dashboardId, setDashboardId] = useState<number | null>(null);
    const [editing, setEditing] = useState(false);
    const [editMode, setEditMode] = useState(false);
    const [autoRefresh, setAutoRefresh] = useState(0);
    const [tick, setTick] = useState(0);
    const [form, setForm] = useState({
        type: "metric",
        title: "",
        module: "role",
        fn: "count",
        field: "",
        group: "",
        bucket: "",
        fields: [] as string[],
        filters: [] as FilterDraft[],
        size: "M" as WidgetConfig["size"],
    });
    const [modules, setModules] = useState<string[]>([]);
    const [fields, setFields] = useState<UiField[]>([]);

    useEffect(() => {
        axiosInstance
            .get("/schema")
            .then(({ data }) =>
                setModules(
                    (data.data as Array<{ module: string }>).map(
                        (item) => item.module
                    )
                )
            )
            .catch(() => setModules([]));
    }, []);

    useEffect(() => {
        if (!editing) return;
        axiosInstance
            .get(`/schema/${form.module}`)
            .then(({ data }) =>
                setFields((data as unknown as { fields: UiField[] }).fields)
            )
            .catch(() => setFields([]));
    }, [editing, form.module]);

    useEffect(() => {
        const loadSaved = async () => {
            try {
                const { data } = await axiosInstance.get("/dashboards");
                const list = data as unknown as Array<{
                    id: number;
                    owner_id: number | null;
                    is_default: boolean;
                    widgets: Array<{
                        id: number;
                        type: string;
                        title: string;
                        size: WidgetConfig["size"];
                        config: WidgetConfig["config"];
                    }>;
                }>;
                const chosen = list.find((item) => item.is_default) ?? list[0];
                if (chosen) {
                    // The system default belongs to nobody: saving must create a copy.
                    setDashboardId(chosen.owner_id === null ? null : chosen.id);
                    setWidgets(
                        chosen.widgets.map((widget) => ({
                            id: `s${widget.id}`,
                            type: widget.type,
                            title: widget.title,
                            size: widget.size,
                            config: widget.config,
                        }))
                    );
                }
            } catch {
                // No saved dashboard: keep the local layout.
            }
        };
        void loadSaved();
    }, []);

    useEffect(() => {
        if (!autoRefresh) return;
        const timer = window.setInterval(
            () => setTick((value) => value + 1),
            autoRefresh * 1000
        );
        return () => window.clearInterval(timer);
    }, [autoRefresh]);

    const persist = useCallback((next: WidgetConfig[]) => {
        setWidgets(next);
        localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
    }, []);

    const save = async () => {
        const payload = {
            name: "My dashboard",
            is_default: true,
            layout: {},
            widgets: widgets.map((widget) => ({
                type: widget.type,
                title: widget.title,
                size: widget.size,
                config: widget.config,
            })),
        };
        const response = dashboardId
            ? await axiosInstance.put(`/dashboards/${dashboardId}`, payload)
            : await axiosInstance.post("/dashboards", payload);
        setDashboardId(response.data.data.id);
    };

    const add = () => {
        const id = `w${Date.now()}`;
        const filter = form.filters
            .filter((item) => item.field)
            .map((item) => ({
                field: item.field,
                op: item.op,
                value: NO_VALUE_OPS.has(item.op) ? null : item.value,
            }));
        const config =
            form.type === "table"
                ? {
                      module: form.module,
                      filter,
                      fields: form.fields.slice(0, 8),
                      limit: 20,
                  }
                : {
                      module: form.module,
                      filter,
                      aggregate: {
                          fn: form.fn,
                          field:
                              form.fn === "count" ? null : form.field || null,
                      },
                      group_by: form.group
                          ? { field: form.group, bucket: form.bucket || null }
                          : null,
                      limit: 20,
                  };
        persist([
            ...widgets,
            {
                id,
                type: form.type,
                title: form.title || form.type,
                size: form.size,
                config,
            },
        ]);
        setEditing(false);
    };

    const move = (index: number, direction: -1 | 1) => {
        const next = [...widgets];
        const target = index + direction;
        if (target < 0 || target >= next.length) return;
        [next[index], next[target]] = [next[target], next[index]];
        persist(next);
    };

    const addFilter = () =>
        setForm({
            ...form,
            filters: [
                ...form.filters,
                { field: fields[0]?.name ?? "", op: "eq", value: "" },
            ],
        });

    const updateFilter = (index: number, patch: Partial<FilterDraft>) =>
        setForm({
            ...form,
            filters: form.filters.map((item, position) =>
                position === index ? { ...item, ...patch } : item
            ),
        });

    const removeFilter = (index: number) =>
        setForm({
            ...form,
            filters: form.filters.filter((_, position) => position !== index),
        });

    const numericFields = fields.filter((field) => field.type === "number");
    const groupField = fields.find((field) => field.name === form.group);
    const dateGroup =
        groupField?.type === "date" || groupField?.type === "datetime";
    const moduleOptions = modules.length ? modules : [form.module];

    return (
        <Box>
            <Card variant="outlined" sx={{ mb: 2 }}>
                <CardContent>
                    <Typography component="h1" variant="h5">
                        {translate("dashboard.welcome", {
                            name: user?.user_name ?? "",
                        })}
                    </Typography>
                </CardContent>
            </Card>

            <Stack direction="row" spacing={1} sx={{ mb: 1 }}>
                <Button
                    variant="contained"
                    onClick={() => setEditMode((value) => !value)}
                >
                    {editMode ? "Done" : "Edit"}
                </Button>
                {editMode && (
                    <>
                        <Button onClick={() => setEditing(true)}>
                            Add widget
                        </Button>
                        <Button onClick={() => void save()}>Save</Button>
                        <Button onClick={() => persist(DEFAULT_WIDGETS)}>
                            Reset
                        </Button>
                    </>
                )}
                <Select
                    size="small"
                    value={autoRefresh}
                    onChange={(event) =>
                        setAutoRefresh(Number(event.target.value))
                    }
                    displayEmpty
                >
                    <MenuItem value={0}>No auto refresh</MenuItem>
                    <MenuItem value={30}>Every 30s</MenuItem>
                    <MenuItem value={60}>Every 60s</MenuItem>
                </Select>
            </Stack>

            <Box
                sx={{
                    display: "grid",
                    gridTemplateColumns: "repeat(12, 1fr)",
                    gap: 2,
                }}
            >
                {widgets.map((widget, index) => (
                    <Box
                        key={widget.id}
                        sx={{ gridColumn: `span ${SIZE_COLUMNS[widget.size]}` }}
                    >
                        <WidgetCard widget={widget} tick={tick} />
                        {editMode && (
                            <Stack direction="row" spacing={1} sx={{ mt: 0.5 }}>
                                <Select
                                    size="small"
                                    value={widget.size}
                                    onChange={(event) =>
                                        persist(
                                            widgets.map((item) =>
                                                item.id === widget.id
                                                    ? {
                                                          ...item,
                                                          size: event.target
                                                              .value as WidgetConfig["size"],
                                                      }
                                                    : item
                                            )
                                        )
                                    }
                                    sx={{ minWidth: 56 }}
                                >
                                    <MenuItem value="S">S</MenuItem>
                                    <MenuItem value="M">M</MenuItem>
                                    <MenuItem value="L">L</MenuItem>
                                </Select>
                                <Button
                                    size="small"
                                    onClick={() => move(index, -1)}
                                >
                                    ↑
                                </Button>
                                <Button
                                    size="small"
                                    onClick={() => move(index, 1)}
                                >
                                    ↓
                                </Button>
                                <Button
                                    size="small"
                                    color="error"
                                    onClick={() =>
                                        persist(
                                            widgets.filter(
                                                (w) => w.id !== widget.id
                                            )
                                        )
                                    }
                                >
                                    Remove
                                </Button>
                            </Stack>
                        )}
                    </Box>
                ))}
            </Box>

            <Dialog open={editing} onClose={() => setEditing(false)}>
                <DialogTitle>Add widget</DialogTitle>
                <DialogContent>
                    <Stack spacing={1.5} sx={{ mt: 1, minWidth: 320 }}>
                        <TextField
                            label="Title"
                            size="small"
                            value={form.title}
                            onChange={(e) =>
                                setForm({ ...form, title: e.target.value })
                            }
                        />
                        <Select
                            size="small"
                            value={form.type}
                            onChange={(e) =>
                                setForm({ ...form, type: e.target.value })
                            }
                        >
                            {["metric", "bar", "line", "pie", "table"].map(
                                (type) => (
                                    <MenuItem key={type} value={type}>
                                        {type}
                                    </MenuItem>
                                )
                            )}
                        </Select>
                        <Select
                            size="small"
                            value={form.module}
                            onChange={(e) =>
                                setForm({
                                    ...form,
                                    module: e.target.value,
                                    field: "",
                                    group: "",
                                    bucket: "",
                                    fields: [],
                                    filters: [],
                                })
                            }
                        >
                            {moduleOptions.map((module) => (
                                <MenuItem key={module} value={module}>
                                    {module}
                                </MenuItem>
                            ))}
                        </Select>
                        {form.type === "table" ? (
                            <Select
                                multiple
                                size="small"
                                value={form.fields}
                                onChange={(e) =>
                                    setForm({
                                        ...form,
                                        fields: e.target.value as string[],
                                    })
                                }
                            >
                                {fields.map((field) => (
                                    <MenuItem
                                        key={field.name}
                                        value={field.name}
                                    >
                                        {field.label}
                                    </MenuItem>
                                ))}
                            </Select>
                        ) : (
                            <>
                                <Select
                                    size="small"
                                    value={form.fn}
                                    onChange={(e) =>
                                        setForm({
                                            ...form,
                                            fn: e.target.value,
                                            field: "",
                                        })
                                    }
                                >
                                    {["count", "sum", "avg", "min", "max"].map(
                                        (fn) => (
                                            <MenuItem key={fn} value={fn}>
                                                {fn}
                                            </MenuItem>
                                        )
                                    )}
                                </Select>
                                <Select
                                    size="small"
                                    displayEmpty
                                    disabled={form.fn === "count"}
                                    value={form.field}
                                    onChange={(e) =>
                                        setForm({
                                            ...form,
                                            field: e.target.value,
                                        })
                                    }
                                >
                                    <MenuItem value="">
                                        {form.fn === "count"
                                            ? "No field"
                                            : "Select a field"}
                                    </MenuItem>
                                    {(form.fn === "sum" || form.fn === "avg"
                                        ? numericFields
                                        : fields
                                    ).map((field) => (
                                        <MenuItem
                                            key={field.name}
                                            value={field.name}
                                        >
                                            {field.label}
                                        </MenuItem>
                                    ))}
                                </Select>
                                <Select
                                    size="small"
                                    displayEmpty
                                    value={form.group}
                                    onChange={(e) =>
                                        setForm({
                                            ...form,
                                            group: e.target.value,
                                            bucket: "",
                                        })
                                    }
                                >
                                    <MenuItem value="">No grouping</MenuItem>
                                    {fields.map((field) => (
                                        <MenuItem
                                            key={field.name}
                                            value={field.name}
                                        >
                                            {field.label}
                                        </MenuItem>
                                    ))}
                                </Select>
                                {dateGroup && (
                                    <Select
                                        size="small"
                                        displayEmpty
                                        value={form.bucket}
                                        onChange={(e) =>
                                            setForm({
                                                ...form,
                                                bucket: e.target.value,
                                            })
                                        }
                                    >
                                        <MenuItem value="">No bucket</MenuItem>
                                        {["day", "week", "month", "year"].map(
                                            (bucket) => (
                                                <MenuItem
                                                    key={bucket}
                                                    value={bucket}
                                                >
                                                    {bucket}
                                                </MenuItem>
                                            )
                                        )}
                                    </Select>
                                )}
                            </>
                        )}
                        <Typography variant="caption" color="text.secondary">
                            Filters
                        </Typography>
                        {form.filters.map((filter, index) => (
                            <Stack
                                key={index}
                                direction="row"
                                spacing={1}
                                alignItems="center"
                            >
                                <Select
                                    size="small"
                                    displayEmpty
                                    value={filter.field}
                                    onChange={(e) =>
                                        updateFilter(index, {
                                            field: e.target.value,
                                        })
                                    }
                                >
                                    <MenuItem value="">Field</MenuItem>
                                    {fields
                                        .filter((field) => field.type)
                                        .map((field) => (
                                            <MenuItem
                                                key={field.name}
                                                value={field.name}
                                            >
                                                {field.label}
                                            </MenuItem>
                                        ))}
                                </Select>
                                <Select
                                    size="small"
                                    value={filter.op}
                                    onChange={(e) =>
                                        updateFilter(index, {
                                            op: e.target.value,
                                        })
                                    }
                                >
                                    {FILTER_OPS.map((op) => (
                                        <MenuItem key={op} value={op}>
                                            {op}
                                        </MenuItem>
                                    ))}
                                </Select>
                                {!NO_VALUE_OPS.has(filter.op) && (
                                    <TextField
                                        size="small"
                                        label="Value"
                                        value={filter.value}
                                        onChange={(e) =>
                                            updateFilter(index, {
                                                value: e.target.value,
                                            })
                                        }
                                    />
                                )}
                                <Button
                                    size="small"
                                    onClick={() => removeFilter(index)}
                                >
                                    ×
                                </Button>
                            </Stack>
                        ))}
                        <Button
                            size="small"
                            disabled={fields.length === 0}
                            onClick={addFilter}
                        >
                            Add filter
                        </Button>
                        <Select
                            size="small"
                            value={form.size}
                            onChange={(e) =>
                                setForm({
                                    ...form,
                                    size: e.target
                                        .value as WidgetConfig["size"],
                                })
                            }
                        >
                            <MenuItem value="S">S</MenuItem>
                            <MenuItem value="M">M</MenuItem>
                            <MenuItem value="L">L</MenuItem>
                        </Select>
                    </Stack>
                </DialogContent>
                <DialogActions>
                    <Button onClick={() => setEditing(false)}>Cancel</Button>
                    <Button
                        variant="contained"
                        disabled={
                            form.type === "table" && form.fields.length === 0
                        }
                        onClick={add}
                    >
                        Add
                    </Button>
                </DialogActions>
            </Dialog>
        </Box>
    );
};
