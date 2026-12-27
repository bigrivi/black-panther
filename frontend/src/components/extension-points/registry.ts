import type {
    AppCommand,
    BulkAction,
    ListToolbarAction,
    RecordPanel,
    WidgetTypeDef,
} from "./types";

const toolbarActions = new Map<string, ListToolbarAction>();
const bulkActions = new Map<string, BulkAction>();
const recordPanels = new Map<string, RecordPanel>();
const widgetTypes = new Map<string, WidgetTypeDef>();

function register<T extends { id: string }>(
    store: Map<string, T>,
    kind: string,
    item: T
): void {
    if (store.has(item.id) && import.meta.env.DEV) {
        // HMR re-runs module registration; replacing keeps the latest closure.
        console.warn(
            `[extension-points] duplicate ${kind} id "${item.id}"; replacing the previous one`
        );
    }
    store.set(item.id, item);
}

function byOrder<T extends { id: string; order?: number }>(
    items: Iterable<T>
): readonly T[] {
    return [...items].sort(
        (left, right) =>
            (left.order ?? 0) - (right.order ?? 0) ||
            left.id.localeCompare(right.id)
    );
}

export function registerListToolbarAction(action: ListToolbarAction): void {
    register(toolbarActions, "list toolbar action", action);
}

export function registerBulkAction(action: BulkAction): void {
    register(bulkActions, "bulk action", action);
}

export function registerRecordPanel(panel: RecordPanel): void {
    register(recordPanels, "record panel", panel);
}

export function registerWidgetType(type: string, definition: WidgetTypeDef): void {
    if (widgetTypes.has(type) && import.meta.env.DEV) {
        console.warn(
            `[extension-points] duplicate widget type "${type}"; replacing the previous one`
        );
    }
    widgetTypes.set(type, definition);
}

export function getListToolbarActions(): readonly ListToolbarAction[] {
    return byOrder(toolbarActions.values());
}

export function getBulkActions(): readonly BulkAction[] {
    return byOrder(bulkActions.values());
}

export function getRecordPanels(): readonly RecordPanel[] {
    return byOrder(recordPanels.values());
}

export function getWidgetType(type: string): WidgetTypeDef | undefined {
    return widgetTypes.get(type);
}

type VisibleExtension<Ctx> = {
    id: string;
    visible?: (ctx: Ctx) => boolean;
};

/**
 * Whether an extension should render.
 *
 * A throwing `visible` hides the extension and logs it; it must never take the
 * page down because one module's predicate broke.
 */
export function isExtensionVisible<Ctx>(
    extension: VisibleExtension<Ctx>,
    ctx: Ctx,
    kind: string
): boolean {
    if (!extension.visible) {
        return true;
    }
    try {
        return extension.visible(ctx);
    } catch (error) {
        console.error(
            `[extension-points] ${kind} "${extension.id}" visible() failed`,
            error
        );
        return false;
    }
}

const commands = new Map<string, AppCommand>();

export function registerCommand(command: AppCommand): void {
    if (commands.has(command.id) && import.meta.env.DEV) {
        console.warn(
            `[extension-points] duplicate command id "${command.id}"; replacing the previous one`
        );
    }
    commands.set(command.id, command);
}

export function getCommands(): readonly AppCommand[] {
    return [...commands.values()];
}
