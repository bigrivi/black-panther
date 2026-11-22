import type { AppModule } from "../registry";

import { ActivityPanel } from "./panel";

const module: AppModule = {
    extensions: {
        panels: [
            {
                id: "activity.timeline",
                title: "Activity",
                order: 10,
                Component: ActivityPanel,
            },
        ],
    },
    locales: {
        en: {
            activity: {
                empty: "No activity yet",
                commentDeleted: "This comment was deleted",
                system: "System",
                changed: "changed",
                placeholder: "Write a comment (plain text)",
                comment: "Comment",
            },
        },
        zh: {
            activity: {
                empty: "暂无活动",
                commentDeleted: "该评论已删除",
                system: "系统",
                changed: "已变更",
                placeholder: "写一条评论（纯文本）",
                comment: "评论",
            },
        },
    },
};

export default module;
