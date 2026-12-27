import type { AppModule } from "@/modules/registry";

import { AuditLogList } from "./audit-log-list";
import { LoginLogList } from "./login-log-list";
import { OperationLogList } from "./operation-log-list";

/**
 * The log pages (P4-1) delivered as a module: their routes come from here, so
 * the authenticated layout does not import them. The menu entries stay in
 * `SYSTEM_RESOURCES`, because the three backend features are system modules and
 * have no `module.py`.
 */
const module: AppModule = {
    routes: [
        { path: "/login-logs", element: <LoginLogList /> },
        { path: "/operation-logs", element: <OperationLogList /> },
        { path: "/audit-logs", element: <AuditLogList /> },
    ],
};

export default module;

export * from "./login-log-columns";
