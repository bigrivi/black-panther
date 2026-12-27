import { useState } from "react";

import { Box, Tab, Tabs } from "@mui/material";

import {
    getBulkActions,
    getListToolbarActions,
    getRecordPanels,
    isExtensionVisible,
} from "./registry";
import type { ListCtx, RecordPanelCtx } from "./types";

type ExtensionSlotProps =
    | { name: "list.toolbar"; ctx: ListCtx }
    | { name: "list.bulk"; ctx: ListCtx; ids: (number | string)[] }
    | ({ name: "record.panels" } & RecordPanelCtx);

const RecordPanels = ({ module, id }: RecordPanelCtx) => {
    const ctx = { module, id };
    const panels = getRecordPanels().filter((panel) =>
        isExtensionVisible(panel, ctx, "record panel")
    );
    const [active, setActive] = useState(0);
    if (!panels.length) {
        return null;
    }
    const index = Math.min(active, panels.length - 1);
    const Current = panels[index].Component;
    return (
        <Box sx={{ mt: 2, borderTop: 1, borderColor: "divider" }}>
            <Tabs
                value={index}
                onChange={(_, value) => setActive(value)}
                aria-label={module}
                variant="scrollable"
            >
                {panels.map((panel) => (
                    <Tab key={panel.id} label={panel.title} />
                ))}
            </Tabs>
            <Box sx={{ pt: 1 }}>
                <Current module={module} id={id} />
            </Box>
        </Box>
    );
};

/**
 * Mount point for one class of extensions.
 *
 * Invisible extensions render nothing; one broken `visible` predicate only
 * hides itself. Handwritten pages use this to opt into the same extensions as
 * the generated list page.
 */
export const ExtensionSlot = (props: ExtensionSlotProps) => {
    if (props.name === "list.toolbar") {
        const { ctx } = props;
        return (
            <>
                {getListToolbarActions()
                    .filter((action) =>
                        isExtensionVisible(action, ctx, "list toolbar action")
                    )
                    .map(({ id, Component }) => (
                        <Component key={id} ctx={ctx} />
                    ))}
            </>
        );
    }
    if (props.name === "list.bulk") {
        const { ctx, ids } = props;
        const bulkCtx = { ...ctx, selectedIds: ids };
        return (
            <>
                {getBulkActions()
                    .filter((action) =>
                        isExtensionVisible(action, bulkCtx, "bulk action")
                    )
                    .map(({ id, Component }) => (
                        <Component key={id} ctx={bulkCtx} ids={ids} />
                    ))}
            </>
        );
    }
    return <RecordPanels module={props.module} id={props.id} />;
};
