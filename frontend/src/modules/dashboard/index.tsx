import type { AppModule } from "../registry";

import {
    BarWidget,
    LineWidget,
    MetricWidget,
    PieWidget,
    TableWidget,
} from "./widgets";

const module: AppModule = {
    extensions: {
        widgets: {
            metric: { Component: MetricWidget },
            bar: { Component: BarWidget },
            line: { Component: LineWidget },
            pie: { Component: PieWidget },
            table: { Component: TableWidget },
        },
    },
};

export default module;
