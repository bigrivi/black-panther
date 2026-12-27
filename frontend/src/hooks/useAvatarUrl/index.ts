import { useEffect, useState } from "react";

import { API_URL } from "@/constants";
import { IUser } from "@/interfaces";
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
    const { data: identity } = useGetIdentity<IUser>();
    // Known to have no avatar: skip the request (it would 404). An explicit
    // refresh after saving a new avatar (version > 0) always fetches, because
    // the cached identity may not have caught up yet.
    const knownNone =
        identity !== undefined &&
        identity !== null &&
        !identity.avatar_id &&
        version === 0;

    useEffect(() => {
        const listener = () => setVersion((current) => current + 1);
        listeners.add(listener);
        return () => {
            listeners.delete(listener);
        };
    }, []);

    useEffect(() => {
        if (knownNone) {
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
    }, [version, knownNone]);

    return url;
};
