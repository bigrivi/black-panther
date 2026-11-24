# Phase 5 验收报告（P5-0 … P5-9）

- 分支：`refactor/full-refactor`
- 提交范围：`e1584a0`（Phase 5 依赖）… `f7440d1`（P5-7 补强）
- 数据库矩阵：MariaDB 本地 + PostgreSQL（socket 集群）
- 结论：九个任务全部完成；双库全量 **429 passed / 7 skipped**，前端 **58 passed**，
  `uv run check` 与双库 `alembic check` 通过。

## 总体验证

| 项目 | 命令 | 结果 |
|---|---|---|
| 后端 MariaDB | `cd backend && .venv/bin/python -m pytest -q` | 429 passed, 7 skipped |
| 后端 PostgreSQL | `TEST_DATABASE_URL='postgresql+asyncpg://postgres@/photinia_scope_test?host=<socket>' .venv/bin/python -m pytest -q` | 429 passed, 7 skipped |
| Lint/格式 | `cd backend && uv run check` | 通过（332 files） |
| 迁移（MariaDB） | `DATABASE_URL='mysql+aiomysql://root:***@127.0.0.1:3306/photinia_db_test' .venv/bin/alembic check` | No new upgrade operations |
| 迁移（PostgreSQL） | `DATABASE_URL='postgresql+asyncpg://postgres@/alembic_pg_test?host=<socket>' .venv/bin/alembic check` | No new upgrade operations |
| 前端 | `cd frontend && npx tsc --noEmit && npm run lint && npm test && npm run build` | 58 passed，构建通过 |

7 个 skip 均为 CF-0 spike（需要 `CF_SPIKE_DATABASE_URL`），不是 Phase 5 功能缺口。

## 前置提交（同一分支，P5-1 之前）

Phase 5 的导入导出、仪表盘、搜索依赖行级数据范围与自定义字段，二者在本分支
先于 P5-1 落地：

- `24c9820 feat(api): add row level data scope, field metadata and error codes`
  - 迁移 `20261120_b2c3d4e5f6a7_data_scope.py`
  - 主要文件：`common/security/data_scope.py`、`common/service/base.py`、
    `common/model/mixin.py`、`middleware/*`、`exception/*`、
    `docs/design/data-scope.md`
  - 测试：`tests/test_data_scope.py`、`tests/test_error_codes.py` 等
- `25d0879 feat(custom-fields): add typed custom fields with read/write roles`
  - 迁移 `20261120_d5e6f7a8b9c0_custom_fields.py`
  - 主要文件：`backend/app/modules/custom_field/*`、前端自定义字段渲染
  - 测试：`test_custom_field_{api,registry,schema,write}.py`、
    `test_custom_fields_model.py`、`tests/spike_custom_fields/*`
  - 文档：`docs/custom-fields/*`

## P5-0 前置检查

- 提交：`d2bd49f docs(refactor): record phase 5 decisions and schema snapshots`
- 文档：`docs/refactor/phase5-preflight.md`、`docs/refactor/NOTES.md`
- 产出：确认了 BetterCRUD 的查询/软删除行为、无字段白名单、审计表结构、
  `BaseHTTPMiddleware` 对 SSE 的影响，以及各模块的 schema 快照。
- 测试：无（文档与快照）。

## P5-1 事件总线

- 提交：`bd4819d feat(event-bus): publish domain events through a database outbox`
- 已完成：
  - 新增 `sys_event_outbox`（迁移 `20261121_e6f7a8b9c0d1_event_outbox.py`）。
  - `publish()` 与业务写入同事务；调度器轮询、`SKIP LOCKED` 领取、指数退避重试、
    保留期清理。
  - `@on_event` 订阅注册；事件处理器失败回到待处理，不阻塞业务事务。
- 主要文件：`backend/app/modules/event_bus/{models,publisher,subscribers,worker}.py`、
  `app/config/settings.py`（`EVENT_*`）
- 测试：`backend/tests/test_event_bus.py`（9 个）
- 文档：`docs/modules/event_bus.md`
- 依赖：无新增。

## P5-2 任务队列

- 提交：`3a5b3d9 feat(task-queue): run background jobs with retries, leases and cancellation`
- 已完成：
  - 新增 `sys_task`（迁移 `20261121_f7a8b9c0d1e2_task_queue.py`）。
  - `@task` 注册、worker 租约/重试/取消/超时、每用户并发上限。
  - CLI `python -m app.cli worker`；`GET/POST /api/task*`（进度、取消、结果下载）。
  - 前端顶栏任务指示器（进度、取消、结果下载）。
- 主要文件：`backend/app/modules/task_queue/*`、`backend/app/cli.py`、
  `frontend/src/components/task-indicator/index.tsx`
- 测试：`backend/tests/test_task_queue.py`（10 个）
- 文档：`docs/modules/task_queue.md`
- 依赖：无新增。

## P5-3 前端扩展点

- 提交：`a5b5009 feat(ui): add module extension points and shared UI infrastructure`
  以及 `7f9d953 feat(ui): add phase 5 module consoles`（各模块前端控制台）
- 已完成：
  - `frontend/src/components/extension-points/` 提供五类注册表：
    `registerListToolbarAction`、`registerBulkAction`、`registerRecordPanel`、
    `registerWidgetType`、`registerCommand`，并带可见性判断与插槽组件。
  - `buildListQuery` 统一列表查询状态；列表页、编辑对话框、users 页接入扩展点。
  - 多标签页上下文（`contexts/tabs.tsx`）、错误翻译与查询字符串工具。
- 测试：`registry.spec.tsx`（10）、`tabs.spec.ts`（4）、
  `error-translation.spec.ts`（2）、`stringify.spec.ts`（3）
- 文档：`frontend/README.md`
- 依赖：无新增。

## P5-4 回收站

- 提交：`e2793c4 feat(recycle-bin): add soft delete listing, restore and purge`
- 已完成：
  - `GET /api/recycle_bin/{module}`、`POST /{module}/restore`、`POST /{module}/purge`。
  - 权限沿用 `{module}:delete`；恢复/彻底删除写审计动作。
  - 软删除记录默认从列表与详情隐藏；前端回收站页面支持恢复与彻底删除。
- 主要文件：`backend/app/modules/recycle_bin/*`、
  `frontend/src/modules/recycle_bin/*`
- 测试：`backend/tests/test_recycle_bin.py`（6 个）
- 文档：`docs/modules/recycle_bin.md`
- 依赖：无新增。

## P5-5 导入导出

- 提交：
  - `a1c389c feat(import-export): add background exports and validated imports`
  - `2812574 feat(import-export): resolve foreign keys by display name`
  - `ba13057 feat(import-export): stream export batches into the writer`
  - `91a7ede feat(ui): pick export columns and choose the import mode`
  - `285f2b0 feat(import-export): add select dropdowns to the xlsx template`
- 已完成：
  - `POST /api/export/{module}`（xlsx/csv，当前筛选或已选行，列选择）走任务队列。
  - 导出按 1000 行分批直接写入只写 xlsx / CSV 缓冲，不累积整表；取消按批次检查。
  - `GET /api/import/{module}/template`（xlsx/csv）：可见标签表头、隐藏
    `fields`（key/label/type）、说明表；select 字段生成 Excel 内联下拉。
  - `POST /api/import/{module}/preview`（校验不写入）与 `/commit`
    （`skip_invalid` / `all_or_nothing` 真事务）；预览存在 `import-preview/`，
    带过期时间并每日清理。
  - 外键按 `__display_field__`（否则首个 text 列表字段）从显示名解析；
    纯数字直接作为 id；重名/未找到按行级错误处理。
  - 前端导出列选择、导入模板下载与模式选择。
- 主要文件：`backend/app/modules/import_export/*`、
  `frontend/src/modules/import_export/*`
- 测试：`backend/tests/test_import_export.py`（13 个，含 1001 行分批、外键、
  模板下拉、回滚）
- 文档：`docs/modules/import_export.md`
- 依赖：`openpyxl==3.1.5`、`defusedxml==0.7.1`；移除 `pandas==2.3.3`、
  `xlsxwriter==3.2.0` 与无调用方的 `backend/app/utils/exporter.py`。

## P5-6 通知中心

- 提交：
  - `153d9e2 feat(notification): add in-app, email and webhook notifications`
  - `1f54b4d chore(config): add search module cap and SSE log exclusion`
  - `932a322 feat(notification): close the oldest SSE stream and revalidate sessions`
- 已完成：
  - 五张表（`notification`、`notification_template`、`notification_rule`、
    `notification_preference`、`notification_channel`）与投递表，迁移
    `20261121_b8c9d0e1f2a3_notifications.py`、
    `20261121_d0e1f2a3b4c5_notification_channels.py`。
  - `notify_on_event` 订阅 P5-1：规则匹配 → 接收人解析 → `{entity}:show` 与
    数据范围过滤 → 偏好 → 安全模板渲染 → 站内信 + 邮件/Webhook 任务。
  - 模板渲染仅白名单变量替换（无 Jinja），输出转义，`link` 强制站内路径。
  - 渠道密钥 Fernet 加密，API 响应脱敏；Webhook 一律走 `safe_http`
    （拒绝内网/回环/云元数据），`POST /api/notification_channel/{id}/test`。
  - 邮件走标准库 `smtplib` + 线程池（未引入 `aiosmtplib`），每用户每小时限流。
  - SSE `GET /api/notification/stream`：Redis Pub/Sub 跨实例扇出、每 15 秒心跳、
    心跳重校验令牌/账号、超并发关闭最旧流；操作日志与请求体日志排除该路径。
  - 前端铃铛、通知页、偏好设置；流不可用时 30 秒轮询兜底。
  - 内置种子：任务成功/失败、改密邮件；`comment.mentioned` 默认规则。
- 主要文件：`backend/app/modules/notification/*`、
  `backend/app/common/safe_http.py`、`frontend/src/components/notification-bell/*`、
  `frontend/src/modules/notification/*`、`frontend/src/pages/profile/preferences.tsx`
- 测试：`backend/tests/test_notification.py`（12 个）
- 文档：`docs/modules/notification.md`
- 依赖：`cryptography==46.0.3`。

## P5-7 记录活动流

- 提交：
  - `61b2e18 feat(activity): add record timelines, comments and mentions`
  - `4e3e121 feat(activity): check record scope for mentions and resolve foreign keys`
  - `f7440d1 test(activity): cover comment edit, delete and attachment upload`
- 已完成：
  - `record_comment`（软删除，一层回复）与 `record_comment_attachment`，
    迁移 `20261121_c9d0e1f2a3b4_record_activity.py`。
  - `GET /api/activity/{module}/{id}` 合并审计变更与评论，游标
    `{created_at}|{last_audit_id}|{last_comment_id}`；先经服务层加载记录。
  - 变更条目标签取自 UI schema；`password`/`custom_data` 仅显示“已变更”；
    外键批量解析显示名（每页 ≤ 100 个）。
  - 评论 CRUD、编辑窗口、`activity:moderate`、纯文本存储、按用户限流。
  - @提及校验用户存在/启用/`{module}:show`/记录级数据范围；`ignored_mentions`
    返回被忽略者；`mentionable` 只返回能看见该记录的用户。
  - 发布 `comment.created` / `comment.mentioned`。
  - 前端活动面板：筛选、加载更多、@补全、附件上传、本人编辑/删除。
- 主要文件：`backend/app/modules/activity/*`、
  `backend/app/modules/audit_log/collector.py`、
  `frontend/src/modules/activity/*`
- 测试：`backend/tests/test_activity.py`（8 个）；前端
  `panel.spec.tsx`（4 个，含 XSS、@提及、编辑/删除、附件）
- 文档：`docs/modules/activity.md`
- 依赖：无新增。

## P5-8 仪表盘部件

- 提交：
  - `9136c3c feat(dashboard): add declarative widgets and saved dashboards`
  - `5b913d5 feat(ui): resize dashboard widgets and cover the editor`
  - `13fd228 feat(ui): build dashboard widget options from the schema`
  - `1c56207 feat(ui): add a dashboard view/edit mode toggle`
  - `f578da4 feat(ui): build dashboard widget filters from the schema`
  - `e46c46e feat(dashboard): rate limit widget data requests`
- 已完成：
  - `dashboard` / `dashboard_widget`（迁移
    `20261121_d1e2f3a4b5c6_dashboards.py`）；S/M/L → 3/6/12 列。
  - `POST /api/dashboard/widget_data`：`{widget_id}` 或 `{config}`；`{module}:list`
    前置，禁止返回 `status: "forbidden"` 且无数据；按用户限流 60 次/分钟。
  - 配置白名单校验：模块、字段、运算符、`sum/avg` 数值字段、日期分桶；
    无原始 SQL/表达式。
  - 日期分桶用方言分支（MariaDB `DATE_FORMAT`、PostgreSQL `date_trunc`）；
    分组截断、366 桶上限、查询超时、按用户 + 配置哈希缓存。
  - `/api/dashboards` CRUD、所有权、默认互斥、种子仪表盘。
  - 前端 CSS Grid、`@mui/x-charts` 五类部件、查看/编辑模式、增删改、排序、
    尺寸、筛选条件、模块/字段/分桶/table 字段来自 UI schema、自动刷新、
    错误/无权限占位。
- 主要文件：`backend/app/modules/dashboard/*`、
  `frontend/src/pages/dashboard/*`、`frontend/src/modules/dashboard/*`
- 测试：`backend/tests/test_dashboard.py`（6 个）；前端
  `widgets.spec.tsx`（3）、`dashboard.spec.tsx`（3）
- 文档：`docs/modules/dashboard.md`
- 依赖：`@mui/x-charts@7.29.1`。

## P5-9 全局搜索与命令面板

- 提交：
  - `24e038e feat(search): add permission-aware global search`
  - `634b3de feat(search): make the module cap configurable and add create commands`
  - `2450801 feat(ui): make the command palette accessible and grouped`
- 已完成：
  - `Field(searchable=...)` 与自定义字段 `searchable` 进入 UI schema；
    `__search_link__` 链接模板。
  - `GET /api/search`：`q` 去空白后 ≥ 2（否则 400）、`%`/`_` 转义、大小写不敏感、
    软删除与数据权限
    经服务层生效；每模块 5 条、单模块 1.5 秒超时、`SEARCH_MAX_MODULES` 并发上限、
    超时标记 `partial`；按用户限流 20 次/分钟；日志不写查询文本。
  - 前端 `Cmd/Ctrl+K`：Pages / Records / Actions 分组、防抖 200ms +
    `AbortController`、↑/↓/Enter/Esc、加载/空状态、首匹配高亮、
    `role="listbox"`/`aria-activedescendant`；页面与记录跳转、内置命令、
    权限感知的“New <module>”。
- 主要文件：`backend/app/modules/search/*`、`backend/app/modules/schema/*`、
  `frontend/src/components/command-palette/*`
- 测试：`backend/tests/test_search.py`（4 个）；前端
  `command-palette.spec.tsx`（4 个）
- 文档：`docs/modules/search.md`
- 依赖：无新增。

## 新增依赖

| 依赖 | 版本 | 用途 |
|---|---|---|
| `openpyxl` | 3.1.5 | 导入导出 xlsx |
| `defusedxml` | 0.7.1 | 安全解析 xlsx 内 XML |
| `cryptography` | 46.0.3 | 渠道密钥 Fernet 加密 |
| `@mui/x-charts` | 7.29.1 | 仪表盘图表 |
| `axios` | 1.21.1 | 前端 HTTP（替换未使用的 `@refinedev/simple-rest`） |

移除：`pandas`、`xlsxwriter`（连同无调用方的导出工具）。

## 新增迁移

按需执行 `alembic upgrade head`：

1. `20261120_b2c3d4e5f6a7_data_scope.py`（前置）
2. `20261120_d5e6f7a8b9c0_custom_fields.py`（前置）
3. `20261121_e6f7a8b9c0d1_event_outbox.py`
4. `20261121_f7a8b9c0d1e2_task_queue.py`
5. `20261121_b8c9d0e1f2a3_notifications.py`
6. `20261121_d0e1f2a3b4c5_notification_channels.py`
7. `20261121_c9d0e1f2a3b4_record_activity.py`
8. `20261121_d1e2f3a4b5c6_dashboards.py`

## 未能验证 / 未能运行

- MySQL 8：仅实测 MariaDB；MySQL 8 未运行。
- Docker / compose 与 GitHub Actions（`act`）：未在当前环境运行。
- 真实浏览器的 SSE 重连、跨进程扇出、令牌过期后服务端关闭流：仅在 ASGI
  集成测试与单元测试中覆盖，未做双进程实测。
- 真实 SMTP 与真实 Webhook 目标：邮件/Webhook 测试使用替身，未连接真实服务。
- 迁移升级演练：仅在空测试库上执行 `alembic check`/建表；未在含数据的旧库上
  演练升级与回滚。
- 开发库 `photinia_db` 仍与迁移存在历史漂移（department 索引名、
  `toy_detail.textarea1`、`toy.position_id` 可空），本轮未处理。

## 与文档假设不符之处

- BetterCRUD 搜索的 `$in`/`$between` 接受逗号分隔字符串；服务层再按列类型转换。
- BetterCRUD 没有字段白名单（V7）；仪表盘、搜索、导出、活动流各自做 schema
  白名单，服务层另有查询denylist。
- `BaseHTTPMiddleware` 下 SSE 可用；仍通过 `OPERA_LOG_EXCLUDES` 跳过操作日志，
  并对该路径关闭代理缓冲。
- `Position` 未声明 `__display_field__`，外键显示名回退到首个 text 字段。
- `dashboard_widget.order` 是实际顺序来源，`dashboard.layout` 只存不读。

## 需要人工决定

1. 通知模板只有 `en`，规范未要求选择用户语言；是否引入用户 locale？
2. 仪表盘 `layout` 是否要读回（当前只存不读，顺序由 `order` 决定）？
3. 导入是否支持 `referenceArray`（当前明确不支持）？
4. 开发库 `photinia_db` 的漂移是否修复（涉及删改索引/列，需先确认备份）。

已处理（原待决定项）：

- 搜索短查询不再依赖 FastAPI 校验，处理函数内显式返回 **400**；`q` 去空白后
  少于 2 个字符即拒绝，`tests/test_search.py` 断言 400。
- 搜索 20 次/分、仪表盘 60 次/分、评论 30 次/分改为按用户 id 计数
  （`rate_limit(..., per_user=True)`），`tests/test_rate_limit.py` 覆盖同一 IP
  下不同用户互不影响。

## 破坏性变更与迁移说明

- 新增 8 个迁移，部署时必须 `alembic upgrade head`。
- 新增配置项：`EVENT_*`、`TASK_*`、`DASHBOARD_*`、`SEARCH_MAX_MODULES`、
  `NOTIFY_*`/`NOTIFICATION_RETENTION_DAYS`/`SECRETS_ENCRYPTION_KEY`、SMTP、
  `COMMENT_*`、`ACTIVITY_EXCLUDE`（见 `backend/.env.example`）。
- `SECRETS_ENCRYPTION_KEY` 为空时允许启动，但无法创建通知渠道。
- 移除 `pandas` / `xlsxwriter` 与 `backend/app/utils/exporter.py`；如有外部脚本
  直接导入该模块，需要改用 `import_export.exporters`。
- 新增权限/资源：`dashboard:*`、`notification_rule/template/channel:*`、
  `activity:moderate`，以及各模块的 `comment` 动作；随权限同步写入数据库。
