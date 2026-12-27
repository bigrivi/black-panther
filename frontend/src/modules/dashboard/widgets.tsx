import type { WidgetData } from "@/components/extension-points";
import { Box, Typography, useTheme } from "@mui/material";
import {
    BarChart,
    LineChart,
    PieChart,
} from "@mui/x-charts";

interface Props {
    config: Record<string, unknown>;
    data?: WidgetData;
}

const rows = (data?: WidgetData) =>
    (data?.data ?? []).map((row) => ({
        label: row.label ?? "",
        value: Number(row.value ?? 0),
    }));

export const MetricWidget = ({ data }: Props) => (
    <Box>
        <Typography variant="h3">
            {data?.status === "forbidden" ? "—" : (data?.data?.[0]?.value ?? "—")}
        </Typography>
    </Box>
);

export const BarWidget = ({ data }: Props) => {
    const theme = useTheme();
    const points = rows(data);
    return (
        <BarChart
            height={220}
            xAxis={[{ scaleType: "band", data: points.map((p) => p.label) }]}
            series={[{ data: points.map((p) => p.value) }]}
            colors={[theme.palette.primary.main]}
        />
    );
};

export const LineWidget = ({ data }: Props) => {
    const theme = useTheme();
    const points = rows(data);
    return (
        <LineChart
            height={220}
            xAxis={[{ scaleType: "point", data: points.map((p) => p.label) }]}
            series={[{ data: points.map((p) => p.value) }]}
            colors={[theme.palette.primary.main]}
        />
    );
};

export const PieWidget = ({ data }: Props) => {
    const theme = useTheme();
    const points = rows(data);
    return (
        <PieChart
            height={220}
            series={[
                {
                    data: points.map((p, index) => ({
                        id: index,
                        value: p.value,
                        label: p.label,
                    })),
                },
            ]}
            colors={[theme.palette.primary.main, theme.palette.secondary.main]}
        />
    );
};

export const TableWidget = ({ data }: Props) => (
    <Box component="table" sx={{ width: "100%", fontSize: 14 }}>
        <tbody>
            {rows(data).map((row) => (
                <tr key={row.label}>
                    <td>{row.label}</td>
                    <td align="right">{row.value}</td>
                </tr>
            ))}
        </tbody>
    </Box>
);
