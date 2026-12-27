import { useEffect, useState } from "react";

import { API_URL } from "@/constants";
import axiosInstance from "@/libs/axios";

const attachmentUrl = (id: number) =>
    `${API_URL}/attachment_file/${id}/download`;

/**
 * Object URL of one attachment, or null while it loads.
 *
 * The download endpoint requires the bearer token, so the file cannot be used
 * directly as an `img` source.
 */
export const useAttachmentUrl = (id?: number) => {
    const [url, setUrl] = useState<string | null>(null);

    useEffect(() => {
        setUrl(null);
        if (id === undefined) {
            return;
        }
        let objectUrl: string | null = null;
        let cancelled = false;
        axiosInstance
            .get(attachmentUrl(id), { responseType: "blob" })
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
    }, [id]);

    return url;
};

/** Save one attachment under its original name. */
export const downloadAttachment = async (id: number, name: string) => {
    const blob = (await axiosInstance.get(attachmentUrl(id), {
        responseType: "blob",
    })) as unknown as Blob;
    const objectUrl = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = objectUrl;
    link.download = name;
    link.click();
    URL.revokeObjectURL(objectUrl);
};
