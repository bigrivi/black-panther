import type { AppModule } from "../registry";

import { NotificationPage } from "./page";

const module: AppModule = {
    routes: [{ path: "/notifications", element: <NotificationPage /> }],
    locales: {
        en: {
            notification: {
                title: "Notifications",
                all: "All",
                unread: "Unread",
                empty: "Nothing here",
                markAll: "Mark all read",
                markRead: "Mark read",
                new: "New",
            },
        },
        zh: {
            notification: {
                title: "通知",
                all: "全部",
                unread: "未读",
                empty: "暂无通知",
                markAll: "全部标为已读",
                markRead: "标记已读",
                new: "新",
            },
        },
    },
};

export default module;
