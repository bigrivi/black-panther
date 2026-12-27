import { useCallback } from "react";

import { confirm } from "@/utils/confirm";
import {
    HttpError,
    useCustomMutation,
    useHandleNotification,
    useInvalidate,
    useTranslate,
} from "@refinedev/core";

/**
 * Revoke one login session after a confirmation prompt.
 *
 * Args:
 *   resource: The list resource to refresh afterwards (`auth/sessions` or
 *     `online_user`).
 *   url: The DELETE url for one session, as a function of its id.
 *
 * Returns:
 *   A handler stable across renders, so it can be a column memo dependency.
 */
export const useKickSession = (
    resource: string,
    url: (sid: string) => string
) => {
    const t = useTranslate();
    const handleNotification = useHandleNotification();
    const invalidate = useInvalidate();
    const { mutateAsync: kick } = useCustomMutation();

    const kickSession = useCallback(
        async (sid: string) => {
            if (!(await confirm({ confirmation: t("sessions.kickConfirm") }))) {
                return;
            }
            try {
                await kick({ url: url(sid), method: "delete", values: {} });
                handleNotification?.({
                    type: "success",
                    message: t("sessions.kicked"),
                    key: "session-kick",
                });
                await invalidate({ resource, invalidates: ["list"] });
            } catch (error) {
                handleNotification?.({
                    type: "error",
                    message:
                        (error as HttpError)?.message ??
                        t("sessions.kickFailed"),
                    key: "session-kick",
                });
            }
        },
        // `url` must be a module-level function; an inline arrow would make the
        // memoized column definitions change on every render.
        [handleNotification, invalidate, kick, resource, t, url]
    );

    return kickSession;
};
