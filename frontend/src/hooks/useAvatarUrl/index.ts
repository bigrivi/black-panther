import { useEffect, useState } from "react";

import { API_URL } from "@/constants";
import axiosInstance from "@/libs/axios";
import { useGetIdentity } from "@refinedev/core";

const listeners = new Set<() => void>();

/** Re-fetch every mounted avatar after the caller saved a new one. */
export const refreshAvatars = () => {
    listeners.forEach((listener) => listener());
};

/**
 * Object URL of the signed-in user's avatar, or null when they have none.
 *
 * The avatar endpoint requires the bearer token, so it cannot be a plain `src`.
 */
export const useAvatarUrl = () => {
    const [version, setVersion] = useState(0);
    const [url, setUrl] = useState<string | null>(null);
    const { data: identity, isLoading } = useGetIdentity<{
        avatar_id?: number | null;
        data?: { avatar_id?: number | null };
    }>();
    // The identity is the raw API envelope, so avatar_id lives under .data.
    // Wait for it to settle before deciding; known-none skips the request
    // (it would 404). An explicit refresh after saving a new avatar
    // (version > 0) always fetches, because the cached identity may lag.
    const avatarId = identity?.data?.avatar_id ?? identity?.avatar_id;
    const waitingForIdentity = isLoading || identity === undefined;
    const knownNone =
        !waitingForIdentity &&
        identity !== null &&
        !avatarId &&
        version === 0;

    useEffect(() => {
        const listener = () => setVersion((current) => current + 1);
        listeners.add(listener);
        return () => {
            listeners.delete(listener);
        };
    }, []);

    useEffect(() => {
        if (waitingForIdentity || knownNone) {
            setUrl(null);
            return;
        }
        let objectUrl: string | null = null;
        let cancelled = false;
        axiosInstance
            .get(`${API_URL}/user/me/avatar`, { responseType: "blob" })
            .then((blob) => {
                if (cancelled) {
                    return;
                }
                objectUrl = URL.createObjectURL(blob as unknown as Blob);
                setUrl(objectUrl);
            })
            .catch(() => {
                if (!cancelled) {
                    setUrl(null);
                }
            });
        return () => {
            cancelled = true;
            if (objectUrl) {
                URL.revokeObjectURL(objectUrl);
            }
        };
    }, [version, waitingForIdentity, knownNone]);

    return url;
};
