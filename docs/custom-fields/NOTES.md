# 自定义字段：与提示词假设不符之处

记录核对或 spike 中发现的、与《Black Panther 运行时自定义字段实施提示词》假设不一致的地方。
证据见 [`preflight.md`](./preflight.md) 与 [`spike-report.md`](./spike-report.md)。日期：2026-11-20。

## 1. 接口与调用链

| 编号 | 提示词假设 | 实际行为 | 处理 |
|---|---|---|---|
| N1 | UI schema 缓存可直接按模块失效 | `get_module_ui_schema` 是 `@lru_cache`，键只有 `(module, type)`（`app/modules/schema/api.py:39`） | CF-6 把实体版本并入缓存键，或在函数内比对版本 |
| N2 | `UiSchema.version` 可承载实体版本 | 现在是常量 `UI_SCHEMA_VERSION = 1`（`app/modules/schema/ui_schema.py:16`） | CF-6 决定新增 `schemaVersion` 字段，勿改动既有 `version` 语义 |
| N3 | 前端列表筛选发送 `$cont` / `$starts` | 实际发送 `$contL` / `$startsL` / `$exclL`（`frontend/src/providers/data-provider/utils/mapOperator.ts`） | CF-5 操作符白名单必须包含 `L` 变体 |
| N4 | 创建钩子只能观察 | `on_before_create(model, background_tasks)` 可返回 dict，BetterCRUD 会 `model_data.update(extra_data)`（`better_crud/service/sqlalchemy/service.py:326`） | CF-3 用它注入 `custom_data` |
| N5 | 更新时可直接用实体旧值 | `on_before_update` 触发时实体已加载、同事务、commit 前；但 `_get` 不带 `FOR UPDATE` | CF-3 在钩子里用 `db.session` 显式 `with_for_update()` 行锁 |
| N6 | `CurrentUser.roles[*].id` 必有值 | `CurrentUser.roles` 可为 `None`，`RolePublicWithoutActions.id` 是 `int \| None`（`app/modules/user/models.py:111`、`app/modules/role/models.py:37`） | CF-4 的 `visible_keys` 跳过 `None` 与无 id 的角色 |
| N7 | 自定义字段可用于嵌套引用实体 | `get_model_field` 按 `.` 拆关系路径，`a.b.custom_data.x` 会被当关系解析 | CF-5 只接受根实体上的 `custom_data.<key>`，其余拒绝 |
| N8 | 响应序列化时可读取当前用户 | `field_serializer` 内 `get_request()` 在单条/列表响应中均可用；无请求上下文时返回 `None` | CF-4 无上下文时返回空 dict（默认拒绝），已验证 |

## 2. 数据库差异（已由 spike 覆盖）

| 编号 | 假设 | 实际 | 处理 |
|---|---|---|---|
| N9 | 文本比较各库一致 | MariaDB 下 `JSON_UNQUOTE` / `as_string()` 返回 utf8mb3，emoji 变 `?`，且与 utf8mb4 参数比较报 `Illegal mix of collations` | MariaDB 用 `JSON_VALUE`（utf8mb4），文本加 `LOWER` 复刻普通列的 ci 行为 |
| N10 | `$isnull` 可用 `as_boolean()` | MariaDB 的 `as_boolean()` 编译为 `CASE ... ELSE false`，缺失键被当作 false | `$isnull/$notnull` 统一用文本表达式 `.is_(None)` / `.isnot(None)` |
| N11 | 布尔按布尔比较 | MariaDB `JSON_VALUE` 输出 `'1'/'0'`，PostgreSQL `->>` 输出 `'true'/'false'` | 按方言比较 JSON 文本；`$isnull` 走 N10 |
| N12 | 数字参数可直接绑定 | PostgreSQL 对 `double precision > character varying` 报错 | 数字参数先 `float()`；拒绝 NaN/inf |
| N13 | NULL 排序各库一致 | MariaDB ASC NULL 在前，PostgreSQL ASC NULL 在后 | 排序前置 `expr.is_(None)`，两库 NULL 均在后 |
| N14 | `$cont` 直接拼 `%value%` | 值中的 `%`、`_` 会成为通配符 | 转义 `\ % _` 并 `LIKE ... ESCAPE '\'` |
| N15 | MariaDB 可存任意 Unicode | 连接串 `charset=utf8` 下 emoji 写入报 `DataError 1366`，影响所有文本列 | **待人工决定**：`backend/.env` 与 CI 改为 `charset=utf8mb4`；否则 MariaDB 的 emoji 标为不支持 |

## 3. 审计与事件

| 编号 | 假设 | 实际 | 处理 |
|---|---|---|---|
| N16 | 可按字段掩码敏感自定义字段 | 审计只按**列名**匹配 `SENSITIVE_FIELDS`；`custom_data` 是整列，值序列化后截断到 2000 字符（`app/modules/audit_log/collector.py`） | CF-3 需在采集之外单独处理 `sensitive`；否则敏感值会以整列 JSON 进入审计 |
| N17 | 有数据导入/导出需要兼容 | 不存在业务数据导入/导出 API（只有 `app/table_import.py` 生成模块代码） | 无需兼容；CF 任务不涉及 |
| N18 | 自定义字段变更可触发 webhook | webhook 由审计行派生，`custom_data` 整列变更会产生 `toy.updated` 类事件 | 可接受；如需字段级事件需另行设计 |

## 4. 数据模型

| 编号 | 假设 | 实际 | 处理 |
|---|---|---|---|
| N19 | `toy` 已具备 `custom_data` 与钩子 | `Toy` 无 `custom_data`、无 `__custom_fields_entity__`，`ToyService` 未覆盖钩子 | CF-1 引入 `CustomFieldsMixin`；CF-3 在 `ToyService` 接钩子 |
| N20 | 新增列后快照无需处理 | `backend/tests/snapshots/{ddl.sql,ddl_postgres.sql,dto_schemas.json}` 是模型契约快照 | CF-1 新增模型/列后重建快照 |

## 5. 未验证项

- MySQL 8 未实测（本机无实例、Docker daemon 不可用、CI 矩阵只有 MariaDB）。spike 仅给出“预计可用”的暂定结论。
- CI 的 MariaDB 10.11 未复跑；本地为 11.5.2。
- MariaDB 的 emoji 支持依赖连接字符集，当前仓库配置未改。

## 6. CF-S 相关

| 编号 | 提示词假设 | 实际 | 处理 |
|---|---|---|---|
| N21 | `InvalidFieldException` 会被现有处理器转换成错误响应 | 应用只在 `register_exception` 里注册了 `BaseExceptionMixin` / `Exception`；`InvalidFieldException` 落到通用 500 处理器，而 Starlette 的 `ServerErrorMiddleware` 会重新抛出，ASGI 测试客户端直接收到异常 | 新增 `@app.exception_handler(InvalidFieldException)`，返回 400 与现有 `{code,msg,error_code,data}` 结构 |
| N22 | 查询字段黑名单只影响 `user` | 覆盖点是 `ServiceBase.get_model_field`，所有 12 个 CRUD feature 共用：`attachment_file`、`audit_log`、`department`、`enum`、`login_log`、`operation_log`、`parameter`、`position`、`resource`、`role`、`toy`、`user` | 全局生效；按模型可用 `__query_deny__` 追加 |

## 7. CF-1 相关

| 编号 | 提示词假设 | 实际 | 处理 |
|---|---|---|---|
| N23 | `default_value` 可直接放在模型里 | 不可空会让“必填但无默认值”的字段定义无法插入 | 改为 `nullable=True` |
| N24 | `@partial_model` 能处理任意基类字段 | 它只改写 `default`，保留 `default_factory`，pydantic 会抛 `cannot specify both default and default_factory`（`label` / `read_roles` / `write_roles` 默认是 `dict`） | 在 `make_optional_field` 中同时清空 `default_factory`，对全部 partial DTO 生效 |
| N25 | `@crud(routes={"exclude": [...]})` 与全局 `exclude` 合并 | 装饰器只做浅合并，传入的 `exclude` 会覆盖全局的 `update_many` | `custom_field` 显式同时排除 `delete_many` 与 `update_many` |
| N26 | `routes={"exclude": [...]}` 会移除 `delete_many` | 生成路径为 `DELETE /{ids}`；`/{ids}/bulk` 是 `update_many` | 用 `openapi()` 断言：无 DELETE、无 `{ids}` 路径 |

### CF-1 迁移验证

- MariaDB 11.5.2（`photinia_db_test`）：`upgrade b2c3d4e5f6a7` → `head` → `downgrade -1` → `head` 成功；`alembic check` 无差异。
- PostgreSQL 16.2（`alembic_pg_test`）：同一往返成功；`alembic check` 无差异。
- 实际 DDL：MariaDB 为 `longtext + json_valid`，PostgreSQL 为 `jsonb`；`toy.custom_data` 可空。
- 拒绝码：无变化。


## 8. CF-2 相关

| 编号 | 提示词假设 | 实际 | 处理 |
|---|---|---|---|
| N27 | `visible_keys` / `system_context` 到 CF-4 才实现 | CF-2 的 `validate_values` 必须强制 `write` 权限，否则可绕过 `write_roles` | 提前在 CF-2 实现 `visibility.py`；CF-4 只接 DTO 序列化、读取过滤与补测试 |
| N28 | `system_context()` 只绕过“空用户即拒绝” | 后台流程同样无角色，若只绕过空用户，带 `read_roles`/`write_roles` 的字段仍会被拦 | `system_context()` 直接返回该实体的全部字段（含 filter/sort），视为受信内部流程 |
| N29 | 错误码全部来自文档枚举 | “有数据后改类型”在文档里没有独立码，`invalid_type` 语义不准确 | 新增内部扩展码 `custom_field.schema_changed`；其余沿用文档枚举 |
| N30 | 覆写 `crud_create_one/update_one` 可显式传 `db_session` 给父类 | 父方法被 `inject_db_session` 装饰，显式传入 `Provide()` 会原样落到方法体（`'Provide' object has no attribute 'add'`） | 覆写不声明/不传递 `db_session`，由父装饰器解析；版本 bump 在父方法提交之后执行 |
| N31 | 序列化 DTO 可包含 `updated_at` | `BaseMixin.updated_at` 使用 `onupdate=func.now()`，更新后该属性被过期；同步的响应校验无法等待异步刷新（`MissingGreenlet`） | `CustomFieldDefPublic` 只暴露 `created_at`，与 `ToyPublic` 等现有 DTO 一致 |
| N32 | 定义校验失败需要新增 `BaseExceptionMixin` 处理器 | `CustomFieldValidationError` 继承 `BaseExceptionMixin` 且 `code=422`，现有处理器即可输出 `{code,msg,data.errors}` | 不新增处理器；`data.errors[]` 带 `type/loc/msg/field/code` |

### CF-2 版本与缓存

- Redis 键 `cf:ver:{entity}` 为主，`custom_field_entity_state.version` 为持久来源；读取失败回落到数据库。
- 定义写入在父类提交后 `bump_version`：持久版本 +1 → 发布 Redis → 清本地缓存。
- 进程缓存键为 `(entity, version)`，同一实体的旧版本条目在装载时清掉。
- 定义模块不开放 `create_many`（`POST /api/custom-field/bulk`）：版本 bump 只覆盖单行创建/更新，而文档只要求 `get_many / get_one / create_one / update_one`；避免批量写入后缓存版本不失效。

## 9. CF-3 相关

| 编号 | 提示词假设 | 实际 | 处理 |
|---|---|---|---|
| N33 | `on_before_*` 钩子可直接写入默认值 | 创建走 `model.model_dump(exclude_unset=True)`，直接赋给模型的默认值会被丢弃 | `apply_custom_data` 返回 `{"custom_data": ...}`，由 BetterCRUD 的 `extra_data` 合并进插入数据 |
| N34 | 已有 service 的钩子都会调用 `super()` | `resource`（创建/更新）、`user`（创建）、`custom_field`（创建/更新）覆盖后未调用；`department`/`role` 只覆盖 `on_after_*`，不受影响 | 已补 `super()`；`resource` 把基类 `extra_data` 与自身 `actions` 合并返回 |
| N35 | 钩子能拿到 `db_session` | BetterCRUD 的 `on_before_update(entity, model, background_tasks)` 没有会话参数 | 用中间件会话 `db.session` 执行 `SELECT ... FOR UPDATE`，并加 `populate_existing` 刷新身份映射，确保并发合并读到已提交值 |
| N36 | 未声明实体的 `custom_data` 一律 422 | 只有 DTO 暴露 `custom_data` 时请求才会携带该字段；许多 DTO 没有该字段，pydantic 直接忽略 | `apply_custom_data` 对“DTO 有 `custom_data` 且非空”的未声明实体抛 422（错误码 `custom_field.invalid_type`，`field=custom_data`）；DTO 未暴露的请求无法在服务层识别，记录为已知限制 |
| N37 | 审计需要字段级处理 | 审计按列记录：`custom_data` 以整列 JSON 字符串写入，截断 2000 字符；`sensitive` 字段仍以原值进入审计（N16） | CF-3 不改变审计行为（文档允许整列差异）；`sensitive` 掩码留给后续联动任务 |

### CF-3 行为约定

- 更新请求未携带 `custom_data` 时完全不触碰已存值（不补默认值、不校验）。
- 携带 `null` 值表示移除该键；必填字段的 `null` 返回 422。
- 写入值始终整体替换为新字典，避免 JSON 就地修改不被 SQLAlchemy 检测。
